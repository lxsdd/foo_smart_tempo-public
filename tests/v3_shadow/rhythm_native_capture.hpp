#pragma once
#include "rhythm_grid_terminal_trial.hpp"
#include "pcm_digest.hpp"
#include <type_traits>
#include <memory>
namespace smart_tempo::rhythm_r6b {
using namespace rhythm_r5f;
// The pull provider owns an exclusive fresh decoder for ONE approved synthetic
// physical track. EOF is an explicit event, never inferred from duration or
// a zero-size data block. No seek, padding, clipping or sample-rate conversion.
struct Format {unsigned rate,channels; std::uint64_t channel_mask;};
inline bool same_format(Format a,Format b){return a.rate==b.rate&&a.channels==b.channels&&a.channel_mask==b.channel_mask;}
enum class PullKind { data,eof };
template<class Sample> struct Block {PullKind kind; Format format; const Sample* samples;std::size_t frames;};
struct CaptureContract {Format format;Frame expected_frames;std::string expected_pcm_sha256;};
// A mutable research record is useful for independent validator tests, but
// cannot itself be returned by a decoder or admitted for native publication.
enum class ResearchCapture { disabled,enabled };
struct CapturedShadowData {ShadowResult rhythm;std::string pcm_sha256;Format format;Frame frames;std::size_t data_blocks;bool eof_observed;
 std::optional<smart_tempo::rhythm_pulse_research::ResearchEvidence> pulse_research{};
 std::optional<smart_tempo::rhythm_grid_research::GridEvidence> grid_research{};
 std::optional<smart_tempo::rhythm_grid_terminal_trial::Decision> terminal_grid_trial{};};
class CapturedShadow;
template<class Pull> CapturedShadow capture(Pull&& pull,const CaptureContract& c,std::function<void()> checkpoint={},std::size_t feature_budget=360000,ResearchCapture research=ResearchCapture::disabled);
// Single owning, immutable snapshot. The private factory moves all analysis
// data into this object only after verified PCM, explicit EOF and finish.
// A moved-from owner cannot be read or published. No mutable aliases escape.
class CapturedShadow final {
 std::shared_ptr<const CapturedShadowData> data_;
 explicit CapturedShadow(CapturedShadowData&& data):data_(std::make_shared<const CapturedShadowData>(std::move(data))){}
 template<class Pull> friend CapturedShadow capture(Pull&&,const CaptureContract&,std::function<void()>,std::size_t,ResearchCapture);
public:
 CapturedShadow(CapturedShadow&&) noexcept=default;
 CapturedShadow& operator=(CapturedShadow&&) noexcept=default;
 CapturedShadow(const CapturedShadow&)=delete;
 CapturedShadow& operator=(const CapturedShadow&)=delete;
 // Pin immutable storage across callbacks which may release the outer owner.
 // Borrowed data() references are valid only while an owner/snapshot survives.
 std::shared_ptr<const CapturedShadowData> snapshot() const {if(!data_)throw std::invalid_argument("capture ownership missing");return data_;}
 const CapturedShadowData& data() const & {if(!data_)throw std::invalid_argument("capture ownership missing");return *data_;}
 const CapturedShadowData& data() const &&=delete;
};
inline bool valid_hash(const std::string& s){return s.size()==64&&s.find_first_not_of("0123456789abcdef")==std::string::npos;}
inline void check_contract(const CaptureContract& c){auto f=c.format;if(f.rate<8000||f.rate>192000||f.channels<1||f.channels>8||!c.expected_frames||!valid_hash(c.expected_pcm_sha256))throw std::invalid_argument("capture contract");if(f.channel_mask){auto v=f.channel_mask;unsigned n=0;while(v){n+=unsigned(v&1);v>>=1;}if(n!=f.channels)throw std::invalid_argument("channel mask");}}
// Exact feature count strictly before a boundary in a complete contiguous
// physical capture. Uses the extractor's own FFT/hop geometry, not an oracle.
inline Frame capture_features_before(Frame total,Frame boundary,FeatureGeometry geometry){
 if(boundary>total||!geometry.fft_size||!geometry.hop)throw std::invalid_argument("capture feature clock");
 const Frame n=geometry.fft_size,hop=geometry.hop,first=n/2;
 if(total<n||boundary<=first)return 0;
 return std::min(complete_feature_count(total,geometry),(boundary-1-first)/hop+1);
}
inline void validate_capture_events(const std::vector<Event>& events,Span support,const Checkpoint& checkpoint={}){validate_board_events(events,support,checkpoint);}
// Check the complete capture envelope before serializing any derived result.
// This is consistency/provenance of the in-memory result, not re-decoding or
// authenticating acoustic scores against the discarded PCM/feature data.
inline void validate_capture_envelope(const CapturedShadowData& c,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);
 check_contract({c.format,c.frames,c.pcm_sha256});
 const auto& r=c.rhythm;
 if(!c.eof_observed||!r.complete||r.decoded!=c.frames||r.expected!=c.frames||r.rate!=c.format.rate||r.channels!=c.format.channels||!c.data_blocks||c.data_blocks>c.frames||r.views.size()!=8||r.decision.view>=8)throw std::invalid_argument("incomplete receipt");
 const Span extent{0,c.frames};const auto supports=tracking_supports(extent,r.rate);
 for(unsigned i=0;i<8;++i){poll.tick();const auto& v=r.views[i];
  if(v.index!=i||v.global.observations.size()!=1||v.global.onsets.size()!=1||v.local.size()!=supports.size()||v.track.choices.size()!=v.local.size())throw std::invalid_argument("capture view/window count");
  const auto& o=v.global.observations[0];
  if(!(o.id==Identity{1+8192ULL*i,1})||!(v.track.observation==o.id)||o.decoded.begin!=extent.begin||o.decoded.end!=extent.end)throw std::invalid_argument("capture observation identity/extent");
  validate_capture_events(v.global.onsets[0],extent,checkpoint);
  for(std::size_t j=0;j<v.local.size();++j){const auto& w=v.local[j];const auto s=supports[j];
   if(!(w.parent==o.id)||w.support.begin!=s.begin||w.support.end!=s.end||w.analysis.observations.size()!=1||w.analysis.onsets.size()!=1)throw std::invalid_argument("capture local window plan");
   const auto& local=w.analysis.observations[0];
   if(!(local.id==Identity{checked_add(o.id.analysis,j+1),1})||local.decoded.begin!=extent.begin||local.decoded.end!=extent.end)throw std::invalid_argument("capture local identity/extent");
   validate_capture_events(w.analysis.onsets[0],s,checkpoint);
  }
 }
 // A complete contiguous PCM capture has every scheduled acoustic window.
 // Counts are deterministic from the extractor geometry; raw values remain
 // descriptive and cannot be independently replayed after feature disposal.
 const auto clock=section_clock(r.rate);const auto count=section_count(extent,clock);
 if(count>65536||r.sections.size()!=count)throw std::invalid_argument("capture section count");
 const auto geometry=feature_geometry(r.rate);
 for(std::size_t i=0;i<r.sections.size();++i){poll.tick();const auto& e=r.sections[i];const Frame left=Frame(i)*clock.step,t=left+clock.width,right=t+clock.width;
  if(e.left.begin!=left||e.left.end!=t||e.right.begin!=t||e.right.end!=right||e.nleft!=capture_features_before(c.frames,t,geometry)-capture_features_before(c.frames,left,geometry)||e.nright!=capture_features_before(c.frames,right,geometry)-capture_features_before(c.frames,t,geometry))throw std::invalid_argument("capture section geometry");
 }
}
// Pull must keep sample memory valid until next call. The expected digest is
// checked before finish (no analysis of mismatched input). It is only an
// integrity guard, not a feature or a BPM prior. Bounded temporary PCM buffer.
template<class Pull> CapturedShadow capture(Pull&& pull,const CaptureContract& requested,std::function<void()> checkpoint,std::size_t feature_budget,ResearchCapture research){
 // Pin the admitted identity before invoking caller-owned decoder/checkpoint code.
 check_contract(requested);const CaptureContract c=requested;(void)admit_complete_feature_budget(c.format.rate,c.expected_frames,feature_budget);auto check=[&]{if(checkpoint)checkpoint();};check();ShadowSession session(c.format.rate,c.format.channels,c.expected_frames,checkpoint,feature_budget);Sha256 hash;Frame next=0;std::size_t blocks=0;std::vector<float> converted(4096*c.format.channels);
 for(;;){check();auto b=pull();check();if(b.kind==PullKind::eof){if(b.frames||b.samples)throw std::invalid_argument("EOF with data");break;}
  if(b.kind!=PullKind::data||!same_format(c.format,b.format)||!b.samples||!b.frames||b.frames>c.expected_frames-next||b.frames>std::numeric_limits<std::size_t>::max()/c.format.channels)throw std::invalid_argument("decoder block or extent");
  if(blocks==std::numeric_limits<std::size_t>::max())throw std::length_error("decoder block count");
  ++blocks;
  for(std::size_t off=0;off<b.frames;){check();auto n=std::min<std::size_t>(4096,b.frames-off);for(std::size_t j=0;j<n*c.format.channels;++j){double x=static_cast<double>(b.samples[off*c.format.channels+j]);if(!std::isfinite(x)||std::abs(x)>1.)throw std::invalid_argument("SDK sample outside normalized contract");converted[j]=static_cast<float>(x);}update_pcm(hash,converted.data(),n*c.format.channels);session.push(next,converted.data(),n);next+=n;off+=n;}
 }
 if(next!=c.expected_frames)throw std::invalid_argument("EOF extent mismatch");
 auto digest=hash.finish();if(digest!=c.expected_pcm_sha256)throw std::invalid_argument("PCM fingerprint mismatch");check();
 std::optional<smart_tempo::rhythm_pulse_research::ResearchEvidence> evidence;
 std::optional<smart_tempo::rhythm_grid_research::GridEvidence> grid;
 std::optional<smart_tempo::rhythm_grid_terminal_trial::Decision> terminal_grid;
 // Limit the new expensive experimental arm to the existing native music
 // matrix geometry. Other opt-in captures retain their prior evidence.
 const bool grid_scope=c.format.rate==16000&&c.format.channels==1&&c.expected_frames==384000;
 ShadowSession::ResearchObserver observe;
 if(research==ResearchCapture::enabled)observe=[&](const ShadowResult& r,const FeatureRun& raw,GlobalMeasurements& measured,const Checkpoint& cp){
  smart_tempo::rhythm_pulse_research::AssessmentTrace trace;
  evidence=smart_tempo::rhythm_pulse_research::collect_research(r,raw,measured,cp,grid_scope?&trace:nullptr);
  if(grid_scope){
   grid=smart_tempo::rhythm_grid_research::collect(r,raw,measured,*evidence,std::move(trace),cp);
   terminal_grid=smart_tempo::rhythm_grid_terminal_trial::collect(r,raw,measured,*evidence,*grid,cp);
  }
 };
 auto r=session.finish(observe);check();
 if((research==ResearchCapture::enabled)!=evidence.has_value())throw std::logic_error("research capture missing");
 if(grid.has_value()!=(research==ResearchCapture::enabled&&grid_scope)||terminal_grid.has_value()!=grid.has_value())
  throw std::logic_error("grid research capture missing");
 return CapturedShadow(CapturedShadowData{std::move(r),std::move(digest),c.format,next,blocks,true,std::move(evidence),std::move(grid),std::move(terminal_grid)});
}
}
