#pragma once
#include "rhythm_tracking.hpp"
namespace smart_tempo::rhythm_r3 {
struct MeterEvidence {Identity pulse;unsigned beats_per_cycle,accent_phase;double cross_validated_r2,relative_accent_spread;std::size_t cycles;};
// Alternating-cycle cross-validation. Measures repeated accents on an already
// measured beat grid; does not decide a time signature or downbeat.
inline std::vector<MeterEvidence> accent_cycles(const ResearchResult& g,const Track& t,unsigned rate){
 std::vector<MeterEvidence> out;if(!t.stable_source||!rate)return out;
 auto p=std::find_if(g.pulses.begin(),g.pulses.end(),[&](const Pulse& q){return q.id==*t.stable_source;});auto o=std::find_if(g.observations.begin(),g.observations.end(),[&](const Observation& q){return q.id==t.observation;});if(p==g.pulses.end()||o==g.observations.end()||!(p->observation==o->id))throw std::invalid_argument("meter parent");
 const auto& events=g.onsets.at(std::size_t(o-g.observations.begin()));std::vector<double> a;const double period=60.*rate/p->bpm;
 for(std::size_t i=0;i<p->matched.size();++i){Frame b=p->matched[i];if(i&&std::abs(double(b-p->matched[i-1])/period-1)>.25)return out;auto e=std::lower_bound(events.begin(),events.end(),b,[](const Event& x,Frame y){return x.frame<y;});if(e==events.end()||e->frame!=b)throw std::invalid_argument("meter event missing");a.push_back(e->strength);}
 for(unsigned m=2;m<=7;++m){const std::size_t cycles=a.size()/m;if(cycles<4)continue;double mean=std::accumulate(a.begin(),a.begin()+cycles*m,0.)/(cycles*m),ss=0,sse=0;std::vector<double> full(m);
 for(std::size_t i=0;i<cycles*m;++i){ss+=(a[i]-mean)*(a[i]-mean);full[i%m]+=a[i]/cycles;}
 if(mean<=0||ss/(cycles*m)<.0025*mean*mean)continue;
 for(unsigned parity=0;parity<2;++parity){std::vector<double> fit(m);std::size_t count=0;for(std::size_t c=parity;c<cycles;c+=2){++count;for(unsigned b=0;b<m;++b)fit[b]+=a[c*m+b];}for(auto& x:fit)x/=count;for(std::size_t c=1-parity;c<cycles;c+=2)for(unsigned b=0;b<m;++b){double d=a[c*m+b]-fit[b];sse+=d*d;}}
 auto lo=std::min_element(full.begin(),full.end()),hi=std::max_element(full.begin(),full.end());out.push_back({p->id,m,unsigned(hi-full.begin()),1.-sse/ss,(*hi-*lo)/mean,cycles});}
 return out;
}
struct ChangeEvidence {Identity before,after;Span bracket;double before_bpm,after_bpm;};
inline std::vector<ChangeEvidence> change_brackets(const Track& t){std::vector<ChangeEvidence> out;for(std::size_t i=1;i<t.choices.size();++i){const auto& a=t.choices[i-1];const auto& b=t.choices[i];if(!a.source||!b.source||tempo_log_near(a.bpm,b.bpm,.15))continue;std::optional<Frame> left,right;for(auto v:a.matched)if(v>=a.owned.begin&&v<a.owned.end)left=v;for(auto v:b.matched)if(v>=b.owned.begin&&v<b.owned.end){right=v;break;}if(left&&right&&*left<*right)out.push_back({*a.source,*b.source,{*left,*right},a.bpm,b.bpm});}return out;}
} // namespace
