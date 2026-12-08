#pragma once
#include "rhythm_quality.hpp"
namespace smart_tempo::rhythm_r5b {
using namespace rhythm_r5;
// Disjoint spectral regions, plus the full-view reference. These are correlated
// transformations of the same observations, never independent votes.
struct View { unsigned index; ResearchResult global; std::vector<LocalSlice> local; Track track; };
// Common whole-track evidence context. Lazily admit each original view
// and reuse its exact scores across analytical consumers in this pass.
class GlobalMeasurements {
 const std::vector<View>& views_;unsigned rate_;
 std::array<std::optional<BoardMeasurements>,8> boards_;
public:
 GlobalMeasurements(const std::vector<View>& views,unsigned rate):views_(views),rate_(rate){
  if(!rate||views.size()!=8)throw std::invalid_argument("global measurement clock/views");
 }
 GlobalMeasurements(const GlobalMeasurements&)=delete;GlobalMeasurements& operator=(const GlobalMeasurements&)=delete;
 bool bound(const std::vector<View>& vs,unsigned rate)const{return &vs==&views_&&rate==rate_;}
 BoardMeasurements& board(unsigned i,const Checkpoint& checkpoint={}){
  WorkPoll poll(checkpoint);poll.check();const auto& v=views_.at(i);
  if(v.index!=i||v.global.observations.size()!=1||views_[0].global.observations.size()!=1)
   throw std::invalid_argument("global measurement view");
  const auto a=v.global.observations.front();const auto b=views_[0].global.observations.front();
  if(a.id.analysis!=1+8192ULL*i||a.decoded.begin!=b.decoded.begin||a.decoded.end!=b.decoded.end)
   throw std::invalid_argument("global measurement extent");
  auto& slot=boards_.at(i);if(!slot)slot.emplace(v.global,0,rate_,checkpoint);
  return *slot;
 }
 std::size_t computed()const{std::size_t n=0;for(const auto& b:boards_)if(b)n+=b->computed();return n;}
 std::size_t hits()const{std::size_t n=0;for(const auto& b:boards_)if(b)n+=b->hits();return n;}
};
inline Evidence global_measure(const std::vector<View>& views,unsigned i,const Pulse& p,unsigned rate,
 const Checkpoint& checkpoint,GlobalMeasurements* measured){
 if(measured){
  if(!measured->bound(views,rate))throw std::invalid_argument("global measurement scope");
  return measured->board(i,checkpoint).get(p,checkpoint);
 }
 const auto& v=views.at(i);
 return measure(p,v.global.onsets.at(0),v.global.observations.at(0).decoded,rate,checkpoint);
}
inline Features spectral_view(const Features& f,unsigned index,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(index>3)throw std::invalid_argument("view index");
 validate_features(f,false,checkpoint);
 Features out=f;
 if(index)for(auto& r:out.runs)for(auto& x:r.frames){poll.tick();for(unsigned b=0;b<bands;++b)if(b/2!=index-1)x.flux[b]=0;}
 return out;
}
inline View analyze_view(const Features& f,unsigned index,const Checkpoint& checkpoint={}){
 if(f.runs.size()!=1)throw std::invalid_argument("single run research contract");
 if(index>7)throw std::invalid_argument("view identity");
 auto run=[&](const Features& v)->View{auto g=analyze(v,1+8192ULL*index,checkpoint);auto l=tracking_windows(v,g,checkpoint);auto t=track(g,l,0,v.rate,checkpoint);
 return {index,std::move(g),std::move(l),std::move(t)};};
 if(index%4==0){validate_features(f,false,checkpoint);return run(f);}
 const auto v=spectral_view(f,index%4,checkpoint);return run(v);
}
struct PulseWitness {unsigned view; Identity id; double bpm, score; std::size_t matched;};
inline std::vector<PulseWitness> witnesses(const View& v,unsigned rate){
 std::vector<PulseWitness> w;auto span=v.global.observations.at(0).decoded;
 for(auto& p:v.global.pulses){auto e=measure(p,v.global.onsets.at(0),span,rate);if(e.score>=.58)w.push_back({v.index,p.id,p.bpm,e.score,p.matched.size()});}
 return w;
}
// Check the selected-source object rather than reconstructing it from BPM.
inline const Pulse* selected(const View& v){
 if(!v.track.stable_source)return nullptr;
 auto p=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& p){return p.id==*v.track.stable_source;});
 if(p==v.global.pulses.end()||!(p->observation==v.track.observation))throw std::invalid_argument("foreign selected source");
 return &*p;
}
struct CrossView {unsigned a,b; Identity source_a,source_b; double bpm_a,bpm_b; double exclusive_a,exclusive_b; unsigned numerator,denominator;};
// One-to-one timestamp matching allows different band attack delays;
// exclusive-event fractions are diagnostic, not a conflict decision.
inline std::size_t matching(const std::vector<Frame>& a,const std::vector<Frame>& b,Frame tolerance,const Checkpoint& checkpoint={}){
 return match_frames(a.begin(),a.end(),b.begin(),b.end(),tolerance,checkpoint);
}
inline std::vector<CrossView> cross_relations(const std::vector<View>& views,unsigned rate){
 if(!rate)throw std::invalid_argument("rate");
 std::vector<CrossView> out;
 for(std::size_t i=1;i<views.size();++i)for(std::size_t j=i+1;j<views.size();++j){if(views[i].index/4!=views[j].index/4||views[i].index%4==0||views[j].index%4==0)continue;auto a=selected(views[i]),b=selected(views[j]);if(!a||!b)continue;unsigned va=views[i].index,vb=views[j].index;if(a->bpm<b->bpm){std::swap(a,b);std::swap(va,vb);}unsigned n=0,d=0;double err=.015;
 for(unsigned x=2;x<=7;++x)for(unsigned y=1;y<x;++y)if(std::gcd(x,y)==1){double e=std::abs(std::log((a->bpm/b->bpm)/(double(x)/y)));if(e<err){err=e;n=x;d=y;}}
 if(!n)continue;
 auto common=matching(a->matched,b->matched,rate/40);double ea=1.-double(common)/a->matched.size(),eb=1.-double(common)/b->matched.size();out.push_back({va,vb,a->id,b->id,a->bpm,b->bpm,ea,eb,n,d});}
 return out;
}
// Refine tempo-change brackets using the observed matched event intervals from
// both adjacent windows, including their overlap. No inferred boundary point.
struct RefinedChange {Identity before,after;Span original,bracket;std::size_t left_count,right_count;bool refined;};
inline std::vector<RefinedChange> refine_changes(const Track& t,unsigned rate){
 if(!rate)throw std::invalid_argument("rate");
 std::vector<RefinedChange> out;
 for(auto& old:change_brackets(t)){
 auto a=std::find_if(t.choices.begin(),t.choices.end(),[&](const SliceChoice& c){return c.source&&*c.source==old.before;});auto b=std::find_if(t.choices.begin(),t.choices.end(),[&](const SliceChoice& c){return c.source&&*c.source==old.after;});if(a==t.choices.end()||b==t.choices.end())throw std::invalid_argument("change source");
 RefinedChange q{old.before,old.after,old.bracket,old.bracket,0,0,false};
 // Only extend evidence toward the boundary if consecutive intervals support
 // that pulse and disfavor the competing pulse, not merely an isolated onset.
 auto supports=[&](Frame x,Frame y,double bpm,double other){if(y<=x)return false;double interval=double(y-x),p=60.*rate/bpm,o=60.*rate/other;return std::abs(interval/p-1)<=.10&&std::abs(interval/o-1)>.15;};
 Frame left=old.bracket.begin,right=old.bracket.end;
 for(std::size_t k=2;k<a->matched.size();++k)if(a->matched[k]<=right&&a->matched[k]>=left&&supports(a->matched[k-2],a->matched[k-1],a->bpm,b->bpm)&&supports(a->matched[k-1],a->matched[k],a->bpm,b->bpm)){left=a->matched[k];++q.left_count;}
 for(std::size_t k=b->matched.size();k>2;--k){auto z=k-3;if(b->matched[z]>=left&&b->matched[z]<=right&&supports(b->matched[z],b->matched[z+1],b->bpm,a->bpm)&&supports(b->matched[z+1],b->matched[z+2],b->bpm,a->bpm)){right=b->matched[z];++q.right_count;}}
 if(left<right&&(left>old.bracket.begin||right<old.bracket.end)){q.bracket={left,right};q.refined=true;}out.push_back(q);
 }return out;
}
// Exact same DFT grid, but reuse the regularly spaced phase step. Reset the
// recurrence every 128 frames to bound numerical drift; handle irregular clocks.
inline std::vector<SpectralBin> fast_tempogram(const FeatureRun& r,Span span,unsigned rate){
 const auto input=prepare_tempogram(r,span,rate);const auto& frames=input.centers;const auto& y=input.values;const auto norm=input.norm;
 if(norm<=1e-12)return {};
 auto step=frames[1]-frames[0];for(std::size_t i=1;i<frames.size();++i)if(frames[i]-frames[i-1]!=step)return direct_tempogram(input,span,rate);
 std::vector<SpectralBin> out;for(unsigned bpm=30;bpm<=360;++bpm){double omega=2*pi*bpm/(60.*rate);auto rot=std::polar(1.,omega*step);std::complex<double> phase{},sum{};for(std::size_t i=0;i<y.size();++i){if(i%128==0)phase=std::polar(1.,omega*double(frames[i]-span.begin));sum+=y[i]*phase;phase*=rot;}out.push_back({double(bpm),std::min(1.,std::abs(sum)/norm)});}return out;
}
} // namespace
