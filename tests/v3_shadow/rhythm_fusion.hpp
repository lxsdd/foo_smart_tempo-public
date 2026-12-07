#pragma once
#include "rhythm_multiview.hpp"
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
struct Fusion {Track::Status status=Track::Status::insufficient; std::optional<Identity> source; unsigned view=0; double bpm=0; std::string reason="base_unchanged"; std::vector<Family> families; std::vector<Conflict> conflicts; std::vector<Identity> decision_witnesses;};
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
inline Fusion fuse(const std::vector<View>& vs,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||vs.size()!=8)throw std::invalid_argument("fusion views");
 Fusion out;auto done=[&]()->Fusion{poll.check();return std::move(out);};std::vector<Member> members;std::vector<Identity> ids;
 auto span=vs[0].global.observations.at(0).decoded;
 for(unsigned i=0;i<8;++i){poll.check();auto& v=vs[i];if(v.index!=i||v.global.observations.size()!=1||v.global.onsets.size()!=1)throw std::invalid_argument("view order");
 auto o=v.global.observations[0];if(o.id.analysis!=1+8192ULL*i||o.decoded.begin!=span.begin||o.decoded.end!=span.end)throw std::invalid_argument("view clock");
 validate_track(v.track,v.global,v.local,rate,checkpoint);auto win=selected(v);
 for(auto& p:v.global.pulses){if(p.id.analysis!=o.id.analysis||!(p.observation==o.id)||!p.id.serial||std::find(ids.begin(),ids.end(),p.id)!=ids.end())throw std::invalid_argument("source identity");ids.push_back(p.id);
 auto e=measure(p,v.global.onsets[0],span,rate,checkpoint);if(e.score>=.58&&repeated(p,span,rate))members.push_back({i,p.id,p.bpm,e.score,win==&p,p.matched});}}
 std::sort(members.begin(),members.end(),[&](auto& a,auto& b){poll.tick();if(a.score!=b.score)return a.score>b.score;return std::tie(a.view,a.id.serial)<std::tie(b.view,b.id.serial);});
 for(const auto& m:members){poll.tick();auto it=std::find_if(out.families.begin(),out.families.end(),[&](auto& f){poll.tick();return aligned(f.anchor,m,rate,checkpoint);});if(it==out.families.end())out.families.push_back({m,{m}});else it->members.push_back(m);}
 const auto base=selected(vs[0]);out.status=vs[0].track.status;if(base){out.source=base->id;out.bpm=base->bpm;}
 // Noninteger competing pulses must coexist within one acoustic perspective,
 // span both halves and be linked to the proposed source by phase/time.
 // Apply identically to the baseline and any recovery proposal.
 auto find_conflicts=[&](const auto& candidate){
 for(unsigned i=0;i<8;++i)for(auto q:relations(vs[i].global,0,rate,checkpoint)){
 const Member *a=nullptr,*b=nullptr;for(auto& m:members){poll.tick();if(m.id==q.a)a=&m;if(m.id==q.b)b=&m;}
 if(a&&b&&(aligned(*a,candidate,rate,checkpoint)||aligned(*b,candidate,rate,checkpoint)))out.conflicts.push_back({q.a,q.b,i});}
 return !out.conflicts.empty();};
 if(base){if(find_conflicts(*base)){out.status=Track::Status::ambiguous;out.source.reset();out.bpm=0;out.reason="coexisting_noninteger_pulses";out.decision_witnesses={base->id};return done();}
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
 out.status=Track::Status::stable;out.source=w.id;out.view=w.view;out.bpm=w.bpm;out.reason="phase_corroborated_view";out.decision_witnesses={w.id,proposal.raw,proposal.other};return done();
}
inline void validate_fusion(const Fusion& x,const std::vector<View>& vs,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();auto y=fuse(vs,rate,checkpoint);if(x.status!=y.status||!(x.source==y.source)||x.view!=y.view||x.bpm!=y.bpm||std::string(x.reason)!=y.reason||x.families.size()!=y.families.size()||x.conflicts.size()!=y.conflicts.size()||x.decision_witnesses!=y.decision_witnesses)throw std::invalid_argument("fusion terminal mismatch");
 auto equal=[&](const Member& a,const Member& b){poll.tick();return a.id==b.id&&a.view==b.view&&a.bpm==b.bpm&&a.score==b.score&&a.selected==b.selected&&a.matched.size()==b.matched.size()&&std::equal(a.matched.begin(),a.matched.end(),b.matched.begin(),[&](Frame x,Frame y){poll.tick();return x==y;});};
 for(std::size_t i=0;i<x.families.size();++i){auto& a=x.families[i];auto& b=y.families[i];if(!equal(a.anchor,b.anchor)||a.members.size()!=b.members.size())throw std::invalid_argument("family mismatch");for(std::size_t j=0;j<a.members.size();++j)if(!equal(a.members[j],b.members[j]))throw std::invalid_argument("member mismatch");}
 for(std::size_t i=0;i<x.conflicts.size();++i){poll.tick();if(!(x.conflicts[i].a==y.conflicts[i].a)||!(x.conflicts[i].b==y.conflicts[i].b)||x.conflicts[i].view!=y.conflicts[i].view)throw std::invalid_argument("conflict mismatch");}
 poll.check();
}
} // namespace
