#include "stdafx.h"
#include "bpm_analyzer_factory.h"
#include "modern_bpm_analyzer.h"
#include "../../tests/v3_shadow/rhythm_shadow.hpp"
#include "../../tests/v3_shadow/fixture_path_policy.hpp"
#include <chrono>
#include <thread>

namespace {
// Deliberately separate from the default, writable analyzer. Preview uses
// the same baseline engine as the isolated native capture.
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
        const char* path=track->get_path();
        if(!path||!*path)return reject("missing_path","Missing audio path");
        // Use the actual SDK filesystem contract, including long Windows paths.
        // No guessed URI stripping, filename-derived evidence or rewritten target.
        pfc::string8 canonical,native;
        filesystem::g_get_canonical_path(path,canonical);
        if(canonical.is_empty()||
           !filesystem::getLocalFS()->is_our_path(canonical.get_ptr()))
            return reject("unsupported_filesystem","V3 preview requires a native file");
        if(filesystem::g_is_remote_or_unrecognized(canonical.get_ptr()))
            return reject("remote_filesystem","V3 preview currently requires local media");
        if(!filesystem::g_get_native_path(canonical.get_ptr(),native,abort)||native.is_empty())
            return reject("native_path_unavailable","SDK could not resolve the native audio path");
        const pfc::stringcvt::string_wide_from_utf8 nativeWide(native.get_ptr());
        const auto attributes=GetFileAttributesW(nativeWide.get_ptr());
        if(attributes==INVALID_FILE_ATTRIBUTES||(attributes&FILE_ATTRIBUTE_DIRECTORY))
            return reject("native_file_unavailable","Native audio file is not accessible");
        // Open the SDK canonical identity, not the user-facing/native display path.
        auto checkpoint=[&]{
            while(pause_&&pause_->load()&&!abort.is_aborting()){
                if(cv_&&mutex_){std::unique_lock<std::mutex> lock(*mutex_);
                    cv_->wait(lock,[&]{return !pause_->load()||abort.is_aborting();});}
                else std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
            if(abort.is_aborting())throw std::runtime_error("V3 preview cancelled");
        };
        checkpoint();
        service_ptr_t<file> file_service;service_ptr_t<input_decoder> decoder;
        // Direct SDK decoder, without input_helper's metadb hint hook.
        input_entry::g_open_for_decoding(decoder,file_service,canonical.get_ptr(),abort,false);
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
        const auto result=session->finish_decoder_eof();
        checkpoint();
        const auto& d=result.decision;
        if(!result.complete||result.decoded!=frames||result.expected!=frames)
            return reject("incomplete_capture","Incomplete V3 analysis");
        if(!d.source){
            if(d.bpm!=0)throw std::logic_error("V3 held result has scalar");
            const char* status=nullptr;
            switch(d.status){
                case Track::Status::insufficient:status="insufficient";break;
                case Track::Status::ambiguous:status="ambiguous";break;
                case Track::Status::partial:status="partial";break;
                case Track::Status::variable:status="variable";break;
                default:throw std::logic_error("V3 hold without valid terminal status");
            }
            const auto method=std::string("V3 baseline preview | hold ")+status+" | reason "+d.reason;
            diag_.method=method.c_str();
            diag_.error_reason=d.status==Track::Status::variable?
                "Changing tempo; no single BPM":"No sufficiently supported single pulse; review required";
            return 0.;
        }
        if(d.status!=Track::Status::stable||d.view>=result.views.size())
            throw std::logic_error("V3 terminal state mismatch");
        const auto* source=selected(result.views.at(d.view));
        if(!source||!(source->id==*d.source)||source->bpm!=d.bpm||
           !std::isfinite(d.bpm)||d.bpm<=0.)
            throw std::logic_error("V3 terminal candidate provenance");
        diag_.is_uncertain=false;
        diag_.decision_class="read_only_measured_candidate";
        const std::string method="V3 baseline preview | view "+std::to_string(d.view)+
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
