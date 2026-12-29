#pragma once
#include "rhythm_multiview.hpp"
#include "rhythm_layer_relation.hpp"
#include <array>
#include <tuple>
#include <string>
#include <utility>
namespace smart_tempo::rhythm_r5c {
using namespace rhythm_r5b;
// Research only. No probability, metadata, or tag writer. Correlated views
// are compared by corroboration, not counted as independent likelihoods.
struct Member {unsigned view; Identity id; double bpm, score; bool selected; std::vector<Frame> matched;};
struct Family {Member anchor; std::vector<Member> members;};
struct Conflict {Identity a,b; unsigned view;};
// Source-linked decision veto, not a second candidate or a synthetic BPM.
struct SpectralCoverConflict {
 unsigned proposed_view;
 Identity proposed_source,a,b,covering;
 bool operator==(const SpectralCoverConflict& other)const{
  return proposed_view==other.proposed_view&&proposed_source==other.proposed_source&&
         a==other.a&&b==other.b&&covering==other.covering;
 }
};
struct Fusion {Track::Status status=Track::Status::insufficient; std::optional<Identity> source; unsigned view=0; double bpm=0; std::string reason="base_unchanged"; std::vector<Family> families; std::vector<Conflict> conflicts; std::vector<Identity> decision_witnesses;std::optional<SpectralCoverConflict> spectral_cover_conflict{};};
template<class A,class B> inline bool aligned(const A& a,const B& b,unsigned rate,const Checkpoint& checkpoint={}){
 if(!tempo_log_near(a.bpm,b.bpm,.008)||a.matched.empty()||b.matched.empty())return false;
 const auto tol=Frame(std::min(.025*rate,.10*60.*rate/std::max(a.bpm,b.bpm)));
 auto n=matching(a.matched,b.matched,tol,checkpoint);
 return double(n)/std::min(a.matched.size(),b.matched.size())>=.70;
}
inline bool repeated(const Pulse& p,Span span,unsigned rate){
 // Require sustained evidence in both halves, not only an isolated fill.
 auto mid=span.begin+(span.end-span.begin)/2;
 auto n=std::lower_bound(p.matched.begin(),p.matched.end(),mid)-p.matched.begin();
 double expected=double(span.end-span.begin)*p.bpm/(120.*rate);
 return n>=.65*expected&&p.matched.size()-n>=.65*expected;
}
// Conservative v3-only selection change. The original covering-grid rule
// still suppresses a noninteger relation for ordinary subdivision. A faster
// common grid cannot erase independently repeated acoustic layers when that
// exact grid is proposed as the scalar. Do not select either layer by timbre.
template<class Candidate> inline std::optional<SpectralCoverConflict> covering_layer_conflict(
 const Candidate& proposed,unsigned proposed_view,const ResearchResult& raw,unsigned rate,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||proposed_view>=8||raw.observations.size()!=1||raw.onsets.size()!=1||
    !proposed.id.analysis||!proposed.id.serial||!std::isfinite(proposed.bpm)||proposed.bpm<30||proposed.bpm>360)
  throw std::invalid_argument("spectral covering conflict clock or source");
 const auto span=raw.observations[0].decoded;
 if(span.begin>=span.end)throw std::invalid_argument("spectral covering conflict extent");
 // A 3:2, 4:3 etc. pair needs a common grid at least three times its
 // slower member. Cheap feasibility check before the complete raw ledger.
 // Candidates are restricted to the engine's measured >=30 BPM range.
 if(proposed.bpm<90.*std::exp(-.015-.008))return std::nullopt;
 const auto tol=Frame(std::min(.025*rate,.10*60.*rate/proposed.bpm));
 for(const auto& row:relation_evidence(raw,0,rate,checkpoint,measured)){
  poll.tick();if(!row.covering_source)continue;
  auto source=[&](Identity id)->const Pulse&{
   auto it=std::find_if(raw.pulses.begin(),raw.pulses.end(),[&](const auto& p){poll.tick();return p.id==id;});
   if(it==raw.pulses.end())throw std::invalid_argument("spectral covering source identity");
   return *it;
  };
  const auto& a=source(row.pair.a);const auto& b=source(row.pair.b);const auto& cover=source(*row.covering_source);
  if(!tempo_log_near(cover.bpm/a.bpm,double(row.pair.denominator),.015)||
     !tempo_log_near(cover.bpm/b.bpm,double(row.pair.numerator),.015)||
     !aligned(proposed,cover,rate,checkpoint)||
     matching(proposed.matched,cover.matched,tol,checkpoint)<.85*std::max(proposed.matched.size(),cover.matched.size())||
     !repeated(a,span,rate)||!repeated(b,span,rate)||!repeated(cover,span,rate))continue;
  const auto layer=layer_relation(raw,0,row,checkpoint);
  if(layer.sustained&&layer.spectrum.distinct){poll.check();return SpectralCoverConflict{proposed_view,proposed.id,a.id,b.id,cover.id};}
 }
 poll.check();return std::nullopt;
}
template<class Candidate> inline bool apply_covering_layer_conflict(Fusion& f,const Candidate& proposed,
 unsigned proposed_view,const ResearchResult& raw,unsigned rate,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){
 if(!f.conflicts.empty()||f.spectral_cover_conflict)throw std::invalid_argument("spectral covering conflict precedence");
 const auto conflict=covering_layer_conflict(proposed,proposed_view,raw,rate,checkpoint,measured);
 if(!conflict)return false;
 f.conflicts.push_back({conflict->a,conflict->b,4});
 f.spectral_cover_conflict=conflict;
 f.status=Track::Status::ambiguous;f.source.reset();f.bpm=0;
 f.reason="spectral_cover_grid_conflict";
 return true;
}
inline Fusion fuse(const std::vector<View>& vs,unsigned rate,const Checkpoint& checkpoint={},GlobalMeasurements* shared=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||vs.size()!=8)throw std::invalid_argument("fusion views");
 GlobalMeasurements local(vs,rate);auto& measured=shared?*shared:local;
 if(!measured.bound(vs,rate))throw std::invalid_argument("fusion measurement scope");
 Fusion out;auto done=[&]()->Fusion{poll.check();return std::move(out);};std::vector<Member> members;std::vector<Identity> ids;
 auto span=vs[0].global.observations.at(0).decoded;
 for(unsigned i=0;i<8;++i){poll.check();auto& v=vs[i];if(v.index!=i||v.global.observations.size()!=1||v.global.onsets.size()!=1)throw std::invalid_argument("view order");
 auto o=v.global.observations[0];if(o.id.analysis!=1+8192ULL*i||o.decoded.begin!=span.begin||o.decoded.end!=span.end)throw std::invalid_argument("view clock");
 validate_track(v.track,v.global,v.local,rate,checkpoint);auto win=selected(v);
 for(auto& p:v.global.pulses){if(p.id.analysis!=o.id.analysis||!(p.observation==o.id)||!p.id.serial||std::find(ids.begin(),ids.end(),p.id)!=ids.end())throw std::invalid_argument("source identity");ids.push_back(p.id);
 auto e=measured.board(i,checkpoint).get(p,checkpoint);if(e.score>=.58&&repeated(p,span,rate))members.push_back({i,p.id,p.bpm,e.score,win==&p,p.matched});}}
 std::sort(members.begin(),members.end(),[&](auto& a,auto& b){poll.tick();if(a.score!=b.score)return a.score>b.score;return std::tie(a.view,a.id.serial)<std::tie(b.view,b.id.serial);});
 for(const auto& m:members){poll.tick();auto it=std::find_if(out.families.begin(),out.families.end(),[&](auto& f){poll.tick();return aligned(f.anchor,m,rate,checkpoint);});if(it==out.families.end())out.families.push_back({m,{m}});else it->members.push_back(m);}
 const auto base=selected(vs[0]);out.status=vs[0].track.status;if(base){out.source=base->id;out.bpm=base->bpm;}
 // Noninteger competing pulses must coexist within one acoustic perspective,
 // span both halves and be linked to the proposed source by phase/time.
 // Apply identically to the baseline and any recovery proposal.
 auto find_conflicts=[&](const auto& candidate){
 for(unsigned i=0;i<8;++i)for(auto q:relations(vs[i].global,0,rate,checkpoint,&measured.board(i,checkpoint))){
 const Member *a=nullptr,*b=nullptr;for(auto& m:members){poll.tick();if(m.id==q.a)a=&m;if(m.id==q.b)b=&m;}
 if(a&&b&&(aligned(*a,candidate,rate,checkpoint)||aligned(*b,candidate,rate,checkpoint)))out.conflicts.push_back({q.a,q.b,i});}
 return !out.conflicts.empty();};
 if(base){if(find_conflicts(*base)){out.status=Track::Status::ambiguous;out.source.reset();out.bpm=0;out.reason="coexisting_noninteger_pulses";out.decision_witnesses={base->id};return done();}
 if(apply_covering_layer_conflict(out,*base,0,vs[4].global,rate,checkpoint,&measured.board(4,checkpoint))){out.decision_witnesses={base->id};return done();}
 // A fourfold spread with a measured intermediate subdivision is ambiguous;
 // do not mechanically choose the middle of the hierarchy.
 for(auto& f:out.families)for(auto& m:f.members)if((poll.tick(),m.selected)&&m.view!=0&&tempo_log_near(m.bpm/base->bpm,4.,.015)){
 for(auto& mid:out.families)for(auto& k:mid.members)if((poll.tick(),tempo_log_near(k.bpm/base->bpm,2.,.015))&&matching(k.matched,m.matched,rate/40,checkpoint)>=.7*k.matched.size()){
 out.status=Track::Status::ambiguous;out.source.reset();out.bpm=0;out.reason="unresolved_metric_hierarchy";out.decision_witnesses={base->id,k.id,m.id};return done();}}
 return done();}
 // Only an ambiguous/partial baseline may recover; variable, insufficient
 // and known no-pulse states are not replaced with a global scalar.
 if(out.status!=Track::Status::ambiguous&&out.status!=Track::Status::partial)return done();
 // Families are complete and immutable during recovery; borrow their members.
 struct Proposal {const Member* candidate;Identity raw,other;};std::vector<Proposal> proposals;
 for(auto& f:out.families){for(auto& a:f.members){poll.tick();if(!a.selected||a.view==0||a.view>=4)continue;
 std::optional<Identity> raw,other;for(auto& b:f.members){poll.tick();if(!aligned(a,b,rate,checkpoint))continue;if(b.selected&&b.view==a.view+4)raw=b.id;if(b.view%4!=a.view%4&&b.view%4!=0)other=b.id;}
 if(raw&&other){proposals.push_back({&a,*raw,*other});break;}}}
 if(proposals.size()!=1)return done();
 const auto& proposal=proposals.front();const auto& w=*proposal.candidate; // preserve exact measured source, no averaging
 if(find_conflicts(w)){out.reason="recovery_conflict";out.decision_witnesses={w.id,proposal.raw,proposal.other};return done();}
 for(auto& f:out.families)for(auto& m:f.members)if((poll.tick(),m.selected)&&!tempo_log_near(m.bpm,w.bpm,.008))return done();
 if(apply_covering_layer_conflict(out,w,w.view,vs[4].global,rate,checkpoint,&measured.board(4,checkpoint))){out.decision_witnesses={w.id,proposal.raw,proposal.other};return done();}
 out.status=Track::Status::stable;out.source=w.id;out.view=w.view;out.bpm=w.bpm;out.reason="phase_corroborated_view";out.decision_witnesses={w.id,proposal.raw,proposal.other};return done();
}
inline void validate_fusion(const Fusion& x,const std::vector<View>& vs,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();auto y=fuse(vs,rate,checkpoint);if(x.status!=y.status||!(x.source==y.source)||x.view!=y.view||x.bpm!=y.bpm||std::string(x.reason)!=y.reason||x.families.size()!=y.families.size()||x.conflicts.size()!=y.conflicts.size()||x.decision_witnesses!=y.decision_witnesses||!(x.spectral_cover_conflict==y.spectral_cover_conflict))throw std::invalid_argument("fusion terminal mismatch");
 auto equal=[&](const Member& a,const Member& b){poll.tick();return a.id==b.id&&a.view==b.view&&a.bpm==b.bpm&&a.score==b.score&&a.selected==b.selected&&a.matched.size()==b.matched.size()&&std::equal(a.matched.begin(),a.matched.end(),b.matched.begin(),[&](Frame x,Frame y){poll.tick();return x==y;});};
 for(std::size_t i=0;i<x.families.size();++i){auto& a=x.families[i];auto& b=y.families[i];if(!equal(a.anchor,b.anchor)||a.members.size()!=b.members.size())throw std::invalid_argument("family mismatch");for(std::size_t j=0;j<a.members.size();++j)if(!equal(a.members[j],b.members[j]))throw std::invalid_argument("member mismatch");}
 for(std::size_t i=0;i<x.conflicts.size();++i){poll.tick();if(!(x.conflicts[i].a==y.conflicts[i].a)||!(x.conflicts[i].b==y.conflicts[i].b)||x.conflicts[i].view!=y.conflicts[i].view)throw std::invalid_argument("conflict mismatch");}
 poll.check();
}
} // namespace
