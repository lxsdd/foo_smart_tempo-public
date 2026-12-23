#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>
namespace smart_tempo::rhythm_single_grid_role {
using Profile=std::array<double,4>;
// Exact floor(i*extent/4) without overflow. Native audio is not constrained
// to the synthetic corpus's divisible-by-four frame count.
inline std::uint64_t quarter_boundary(std::uint64_t begin,std::uint64_t end,std::size_t i){
 if(end<begin||end-begin<4||i>4)throw std::invalid_argument("single-grid quarter extent");
 const auto extent=end-begin;
 return begin+(extent/4)*i+((extent%4)*i)/4;
}
// Count only original observed frames. Shared matches cancel in the pairwise
// comparison; all four chronological quarters must positively prefer own.
// A malformed or foreign matched frame is not an abstention or a new beat.
template<class Events,class Matches,class Poll>
bool observed_dominance(const Events& observed,const Matches& own,const Matches& rival,
                        std::uint64_t begin,std::uint64_t end,Poll& poll){
 poll.check();
 const std::array<std::uint64_t,4> limits{quarter_boundary(begin,end,1),quarter_boundary(begin,end,2),
                                        quarter_boundary(begin,end,3),quarter_boundary(begin,end,4)};
 std::array<std::size_t,4> a{},b{};
 auto x=own.begin(),y=rival.begin();
 std::uint64_t previous=0;bool initial=true;std::size_t section=0;
 for(const auto& e:observed){
  poll.tick();const auto f=e.frame;
  if(f<begin||f>=end||(!initial&&f<=previous)||(x!=own.end()&&*x<f)||(y!=rival.end()&&*y<f))
   throw std::invalid_argument("single-grid original frame identity");
  previous=f;initial=false;
  while(f>=limits[section]){poll.tick();++section;}
  const bool p=x!=own.end()&&*x==f,q=y!=rival.end()&&*y==f;
  if(p)++x;
  if(q)++y;
  if(p&&!q)++a[section];
  if(q&&!p)++b[section];
 }
 if(x!=own.end()||y!=rival.end())throw std::invalid_argument("single-grid unobserved match");
 poll.check();
 if(initial||own.empty()||rival.empty())return false;
 std::size_t exclusive=0;
 for(std::size_t i=0;i<a.size();++i){if(a[i]<=b[i])return false;exclusive+=a[i];}
 return exclusive>=6;
}
// Research guard only: re-evaluate the phase of an already measured rate
// independently on each observed section. No new BPM or beat is emitted.
// Keep at most one actual weighted onset per cell; the same existing
// energy/expected-cell scorer is supplied by the capture consumer.
template<class Events,class Poll,class EnergyScore>
Profile profile(const Events& events,std::uint64_t begin,std::uint64_t end,
                double bpm,unsigned rate,Poll& poll,EnergyScore energy_score){
 poll.check();
 if(!rate||end<begin||end-begin<4||!std::isfinite(bpm)||bpm<30||bpm>360)
  throw std::invalid_argument("single-grid role clock");
 const auto max_width=(end-begin)/4+((end-begin)%4!=0);
 const double period=60.*rate/bpm;
 if(double(max_width)/period>=double(std::numeric_limits<long long>::max())/2)
  throw std::length_error("single-grid role cell extent");
 std::uint64_t previous=0;bool initial=true;
 for(const auto& e:events){
  poll.tick();
  if(e.frame<begin||e.frame>=end||(!initial&&e.frame<=previous)||!std::isfinite(e.rms)||e.rms<=0)
   throw std::invalid_argument("single-grid role observation");
  previous=e.frame;initial=false;
 }
 Profile out{};auto first=events.begin();
 for(std::size_t section=0;section<out.size();++section){
  poll.tick();const auto limit=quarter_boundary(begin,end,section+1);
  const auto width=limit-quarter_boundary(begin,end,section);
  const auto last=std::lower_bound(first,events.end(),limit,[](const auto& e,std::uint64_t t){return e.frame<t;});
  double total=0,peak=0,best=0;
  for(auto it=first;it!=last;++it){poll.tick();total+=it->rms;peak=std::max(peak,it->rms);}
  if(!std::isfinite(total))throw std::invalid_argument("single-grid role energy");
  if(last-first>=3&&total>0&&peak>0){
   for(auto anchor=first;anchor!=last;++anchor){
    poll.tick();long long cell=0;bool active=false;double strongest=0,matched=0;std::size_t count=0;
    for(auto it=first;it!=last;++it){
     poll.tick();const double delta=it->frame>=anchor->frame?double(it->frame-anchor->frame):-double(anchor->frame-it->frame);
     const auto k=std::llround(delta/period);
     if(std::abs(delta-double(k)*period)>.12*period)continue;
     if(!active||k!=cell){if(active){matched+=strongest;++count;}active=true;cell=k;strongest=it->rms;}
     else strongest=std::max(strongest,it->rms);
    }
    if(active){matched+=strongest;++count;}
    if(count>=3)best=std::max(best,matched);
   }
   if(best>0)out[section]=energy_score(total,std::min(best,total),peak,width,bpm,rate);
   if(!std::isfinite(out[section])||out[section]<0||out[section]>1.00000000001)
    throw std::invalid_argument("single-grid role score");
  }
  first=last;
 }
 poll.check();return out;
}
// A positive repeated role change, not simply an alternative rate or an
// ambiguous bin, vetoes the proposed global scalar. The 0.92 margin and
// two bins per side are the existing section-transition policy.
inline bool changes(const Profile& proposed,const Profile& rival){
 std::array<int,4> winners{};
 for(std::size_t i=0;i<winners.size();++i){
  const double a=proposed[i],b=rival[i];
  if(!std::isfinite(a)||!std::isfinite(b)||a<0||b<0||a>1.00000000001||b>1.00000000001)
   throw std::invalid_argument("single-grid role profile");
  if(a<=0||b<=0)continue;
  winners[i]=b<.92*a?1:a<.92*b?-1:0;
 }
 return winners[0]!=0&&winners[0]==winners[1]&&winners[2]==winners[3]&&winners[0]==-winners[2];
}
}
