#include "stdafx.h"
#include "bpm_analyzer_factory.h"
#include "v3_native_input.h"
#include "modern_bpm_analyzer.h"
// Use the full observed-anchor phase fit qualified on the two native hosts.
// This translation unit is the only V3 engine consumer in the component.
// Only the read-only preview consumes refined support with section
// and metric-phase decisions. Never use the intermediate grid as a tag.
#define ST3_TRIAL_PHASE 1
#define ST3_PREVIEW_REFINED_CLOCK 1
#include "../../tests/v3_shadow/rhythm_preview.hpp"
#undef ST3_PREVIEW_REFINED_CLOCK
#undef ST3_TRIAL_PHASE
#include "../../tests/v3_shadow/fixture_path_policy.hpp"
#include <chrono>
#include <thread>

namespace {
// Deliberately separate from the default, writable analyzer. Preview uses
// one complete decoder capture, with no tag or routing inputs.
class V3ReadOnlyAnalyzer final : public IBpmAnalyzer {
    std::atomic<uint64_t>* progress_;
    std::atomic<bool>* pause_;
    std::condition_variable* cv_;
    std::mutex* mutex_;
    Diagnostics diag_;
public:
    V3ReadOnlyAnalyzer(std::atomic<uint64_t>* progress, std::atomic<bool>* pause,
                       std::condition_variable* cv, std::mutex* mutex)
        :progress_(progress),pause_(pause),cv_(cv),mutex_(mutex){}
    const Diagnostics& get_diagnostics() const noexcept override {return diag_;}
    double analyze(metadb_handle_ptr track,threaded_process_status&,
                   abort_callback& abort,double,double,const char*,
                   const RoutingLogContext*,bool) override {
        using namespace smart_tempo::rhythm_r5f;
        diag_=Diagnostics{};
        diag_.method="V3 baseline preview";
        diag_.suppress_write=true;
        diag_.is_uncertain=true;
        // Distinguish rejected input from a completed acoustic decision.
        const auto reject=[&](const char* code,const char* reason){
            const auto method=std::string("V3 input | ")+code;
            diag_.method=method.c_str();diag_.error_reason=reason;return 0.;
        };
        if(!track.is_valid())
            return reject("invalid_track","Missing audio track");
        if(track->get_subsong_index()!=0)
            return reject("virtual_subsong","V3 preview currently requires a single-subsong audio file");
        smart_tempo::v3::NativeInput input;
        if (const auto* failure = input.admit(track->get_path(), abort))
            return reject(failure, "V3 preview requires an accessible local audio file");
        auto checkpoint=[&]{
            while(pause_&&pause_->load()&&!abort.is_aborting()){
                if(cv_&&mutex_){std::unique_lock<std::mutex> lock(*mutex_);
                    cv_->wait(lock,[&]{return !pause_->load()||abort.is_aborting();});}
                else std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
            if(abort.is_aborting())throw std::runtime_error("V3 preview cancelled");
        };
        checkpoint();
        auto decoder = input.open_decoder(abort);
        if(!decoder.is_valid())return reject("decoder_unavailable","Could not open audio decoder");
        if(decoder->get_subsong_count()!=1||decoder->get_subsong(0)!=0)
            return reject("decoder_subsong","V3 preview currently requires one physical decoder subsong");
        (void)smart_tempo::rhythm_r8b::admit_decoder_subsong(*decoder.get_ptr());
        decoder->initialize(0,0,abort);
        constexpr std::size_t feature_budget=360000;
        std::unique_ptr<ShadowSession> session;
        unsigned rate=0,channels=0;
        std::uint64_t mask=0;
        Frame frames=0;std::uint64_t reported_ms=0;
        audio_chunk_impl chunk;
        std::vector<float> converted;
        for(;;){
            checkpoint();
            if(!decoder->run(chunk,abort))break; // Actual SDK EOF, not duration.
            checkpoint();
            const auto r=chunk.get_srate();
            const auto c=chunk.get_channels();
            const auto m=static_cast<std::uint64_t>(chunk.get_channel_config());
            const auto count=chunk.get_sample_count();
            const auto* data=chunk.get_data();
            if(!count||!data||r<8000||r>192000||c<1||c>8)
                return reject("pcm_block","Unsupported or empty decoded PCM block");
            if(!session){
                rate=r;channels=c;mask=m;
                if(mask){auto bits=mask;unsigned n=0;while(bits){n+=unsigned(bits&1);bits>>=1;}if(n!=channels)return reject("channel_layout","Invalid audio channel layout");}
                const auto geometry=feature_geometry(rate);
                const Frame maximum=Frame(geometry.fft_size)+Frame(feature_budget)*geometry.hop-1;
                session=std::make_unique<ShadowSession>(rate,channels,ShadowSession::DecoderEofExtent{maximum},checkpoint,feature_budget);
                converted.resize(4096*channels);
            }else if(r!=rate||c!=channels||m!=mask)return reject("format_change","Audio format changed during decode");
            if(count>std::numeric_limits<std::size_t>::max()/channels)
                return reject("sample_count","Invalid decoded sample count");
            for(std::size_t off=0;off<count;){
                checkpoint();
                const auto n=std::min<std::size_t>(4096,count-off);
                for(std::size_t i=0;i<n*channels;++i){
                    const double v=static_cast<double>(data[off*channels+i]);
                    if(!std::isfinite(v)||std::abs(v)>1.)
                        return reject("normalized_pcm","Decoded sample outside V3 normalized PCM contract");
                    converted[i]=static_cast<float>(v);
                }
                session->push(frames,converted.data(),n);frames=checked_add(frames,n);off+=n;
            }
            if(progress_){
                const auto ms=static_cast<std::uint64_t>(double(frames)*1000./rate);
                progress_->fetch_add(ms-reported_ms,std::memory_order_relaxed);reported_ms=ms;
            }
        }
        checkpoint();
        if(!session)return reject("empty_audio","No decoded audio");
        (void)smart_tempo::rhythm_r8b::admit_decoder_subsong(*decoder.get_ptr());
        if (!input.unchanged())
            return reject("carrier_changed", "Audio file identity changed during analysis");
        namespace preview = smart_tempo::rhythm_preview;
        std::optional<preview::Decision> decision;
        const auto result=session->finish_decoder_eof(
            [&](const ShadowResult& r, const FeatureRun& raw, GlobalMeasurements& measured,
                const Checkpoint& cp) {
                decision = preview::evaluate(r, raw, measured, cp);
            });
        checkpoint();
        if (!decision || !result.complete || result.decoded!=frames || result.expected!=frames)
            return reject("incomplete_capture","Incomplete V3 analysis");
        const auto& d = *decision;
        // Retain only the actual complete whole-track board. Do not copy
        // raw samples, generate tempos, re-rank, or invoke the old analyzer.
        // The review inventory cannot influence the terminal decision.
        std::vector<V3ReviewCandidate> review;
        size_t selectedCount = 0, aCount = 0, bCount = 0;
        for (const auto& view : result.views) {
            checkpoint();
            for (const auto& p : view.global.pulses) {
                checkpoint();
                if (p.matched.empty() || !std::isfinite(p.bpm) ||
                    p.bpm < 30. || p.bpm > 360.) continue;
                const auto& measured = preview::measured_source(result, view.index, p.id);
                if (&measured != &p || p.matched.size() > view.global.onsets.at(0).size())
                    throw std::logic_error("V3 review source inventory");
                auto role = V3ReviewCandidate::Role::candidate;
                if (d.source && d.view == view.index && *d.source == p.id) {
                    if (d.bpm != p.bpm) throw std::logic_error("V3 review selected BPM");
                    role = V3ReviewCandidate::Role::selected; ++selectedCount;
                } else if (d.layers && view.index == 4 && d.layers->a == p.id) {
                    if (d.layers->bpm_a != p.bpm) throw std::logic_error("V3 review layer A");
                    role = V3ReviewCandidate::Role::layer_a; ++aCount;
                } else if (d.layers && view.index == 4 && d.layers->b == p.id) {
                    if (d.layers->bpm_b != p.bpm) throw std::logic_error("V3 review layer B");
                    role = V3ReviewCandidate::Role::layer_b; ++bCount;
                }
                review.push_back({p.bpm, view.index, p.id.analysis, p.id.serial,
                    p.matched.size(), view.global.onsets.at(0).size(), role});
            }
        }
        if (selectedCount != (d.source ? 1u : 0u) ||
            aCount != (d.layers ? 1u : 0u) || bCount != (d.layers ? 1u : 0u))
            throw std::logic_error("V3 review terminal identity missing");
        diag_.v3_review_candidates = std::move(review);
        if (!d.source) {
            if (d.bpm != 0) throw std::logic_error("V3 held result has scalar");
            if (d.layers) {
                const auto& pair = *d.layers;
                const auto method = std::string("V3 preview | layers ") +
                    std::to_string(pair.a.analysis) + ":" + std::to_string(pair.a.serial) + " " +
                    std::to_string(pair.b.analysis) + ":" + std::to_string(pair.b.serial);
                diag_.method = method.c_str();
                pfc::string_formatter explanation;
                explanation << "Two simultaneous pulses at " << pfc::format_float(pair.bpm_a, 0, 2)
                            << " and " << pfc::format_float(pair.bpm_b, 0, 2) << " BPM";
                diag_.error_reason = explanation.get_ptr();
                return 0.;
            }
            if (d.route != preview::Route::base) {
                diag_.method = (std::string("V3 preview | hold ") + preview::name(d.route)).c_str();
                switch (d.route) {
                case preview::Route::pause_veto:
                case preview::Route::sparse_veto:
                    diag_.error_reason = "Pulse around a break conflicts with the full-track tempo.";
                    break;
                case preview::Route::band_layers:
                    diag_.error_reason = "Different frequency bands carry overlapping pulses. No single BPM.";
                    break;
                case preview::Route::alternating:
                    diag_.error_reason = "Alternating accents support both normal and double time. Check the beat.";
                    break;
                case preview::Route::layers_veto:
                    diag_.error_reason = "Two rhythm layers persist across a pause. No single BPM.";
                    break;
                case preview::Route::restart_change:
                case preview::Route::transition_veto:
                case preview::Route::density_veto:
                case preview::Route::grid_veto:
                    diag_.error_reason = "Sections disagree on the pulse. Check for a tempo change.";
                    break;
                default:
                    throw std::logic_error("V3 decision missing its measured source");
                }
                return 0.;
            }
            const auto& base = result.decision;
            const char* status = nullptr;
            switch (base.status) {
                case Track::Status::insufficient:status="insufficient";break;
                case Track::Status::ambiguous:status="ambiguous";break;
                case Track::Status::partial:status="partial";break;
                case Track::Status::variable:status="variable";break;
                default:throw std::logic_error("V3 hold without valid terminal status");
            }
            const auto method=std::string("V3 baseline preview | hold ")+status+" | reason "+base.reason;
            diag_.method=method.c_str();
            diag_.error_reason=base.status==Track::Status::variable?
                "Changing tempo. No single BPM." : "No sufficiently supported single pulse. Review required.";
            return 0.;
        }
        const auto* source = &preview::measured_source(result, d.view, *d.source);
        if (!(source->id==*d.source) || source->bpm!=d.bpm)
            throw std::logic_error("V3 terminal candidate provenance");
        diag_.is_uncertain=false;
        diag_.decision_class="read_only_measured_candidate";
        const std::string method=(d.route == preview::Route::base ? std::string("V3 baseline preview") :
            std::string("V3 preview | ") + preview::name(d.route)) + " | view "+std::to_string(d.view)+
            " | source "+std::to_string(source->id.analysis)+":"+std::to_string(source->id.serial);
        diag_.method=method.c_str();
        // No calibrated confidence or implicit production promotion.
        return source->bpm;
    }
};
}

std::unique_ptr<IBpmAnalyzer> BpmAnalyzerFactory::create_v3_preview(
    std::atomic<uint64_t>* progress,std::atomic<bool>* pause,
    std::condition_variable* cv,std::mutex* mutex){
    return std::make_unique<V3ReadOnlyAnalyzer>(progress,pause,cv,mutex);
}

std::unique_ptr<IBpmAnalyzer> BpmAnalyzerFactory::create(
    std::atomic<uint64_t>*   p_progressMillis,
    std::atomic<bool>*        p_pauseFlag,
    std::condition_variable*  p_pauseCv,
    std::mutex*               p_pauseMutex)
{
    return std::make_unique<ModernBpmAnalyzer>(
        p_progressMillis, p_pauseFlag, p_pauseCv, p_pauseMutex);
}
