#pragma once
#include "rhythm_multiview.hpp"
namespace smart_tempo::rhythm_r5e {
using namespace rhythm_r5b;
// Descriptive structural evidence, not a learned boundary detector. Two
// nonoverlapping observed contexts share a boundary; neither crosses a gap.
struct SectionEvidence {Span left,right;std::size_t nleft,nright;double level_log_ratio,flux_log_ratio,spectral_distance;bool spectrum_available;};
struct SectionClock {Frame width,step;};
inline SectionClock section_clock(unsigned rate){
 if(!rate)throw std::invalid_argument("section clock");
 return {Frame(rate)*2,std::max<Frame>(1,rate/4)};
}
inline Frame section_count(Span extent,SectionClock clock){
 if(extent.begin>=extent.end||!clock.width||!clock.step||clock.width>std::numeric_limits<Frame>::max()/2)throw std::invalid_argument("section extent/clock");
 const auto length=extent.end-extent.begin;
 return length<2*clock.width?0:(length-2*clock.width)/clock.step+1;
}
inline std::vector<SectionEvidence> section_evidence(const Features& f,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();validate_features(f,false,checkpoint);
 const auto clock=section_clock(f.rate);const auto width=clock.width,step=clock.step;std::vector<SectionEvidence> out;
 std::size_t budget=65536;
 for(auto& run:f.runs){
 using Vector=std::array<double,bands+1>;std::vector<Vector> prefix(1);std::vector<std::size_t> gaps(1);Frame prev=0;bool first=true;
 for(auto& x:run.frames){poll.tick();const auto delta=first?Frame(f.hop):x.center-prev;if(delta%f.hop)throw std::invalid_argument("off-grid feature clock");gaps.push_back(gaps.back()+(delta!=f.hop));first=false;prev=x.center;auto sum=prefix.back();for(std::size_t b=0;b<bands;++b){sum[b]+=x.flux[b];}sum[bands]+=x.rms*x.rms;if(std::any_of(sum.begin(),sum.end(),[](double v){return !std::isfinite(v);}))throw std::invalid_argument("section prefix overflow");prefix.push_back(sum);}
 const auto count=section_count(run.decoded,clock);if(!count)continue;
 if(count>budget)throw std::length_error("section window budget");
 budget-=static_cast<std::size_t>(count);
 auto index=[&](Frame t){return std::size_t(std::lower_bound(run.frames.begin(),run.frames.end(),t,[](const Feature& x,Frame y){return x.center<y;})-run.frames.begin());};
 for(Frame t=checked_add(run.decoded.begin,width);t<=run.decoded.end-width;){poll.tick();auto i=index(t-width),j=index(t),k=index(t+width);auto nl=j-i,nr=k-j;
 // A truncated feature context is not silently compared against a full one.
 const double expected=double(width)/f.hop;
 // Missing feature centers inside either context or across the shared
 // boundary are not evidence of an acoustic change. At the actual run
 // edges the FFT half-window may legitimately leave unobserved margins.
 const Frame edge=checked_add(Frame(f.fft_size/2),Frame(f.hop));
 const Frame left=t-width,right=t+width;
 if(nl&&nr&&nl>=.8*expected&&nr>=.8*expected&&gaps[k]==gaps[i+1]&&
    run.frames[i].center-left<=(left==run.decoded.begin?edge:Frame(f.hop-1))&&
    right-1-run.frames[k-1].center<=(right==run.decoded.end?edge:Frame(f.hop-1))){Vector a{},b{};double sa=0,sb=0;for(std::size_t d=0;d<=bands;++d){a[d]=(prefix[j][d]-prefix[i][d])/nl;b[d]=(prefix[k][d]-prefix[j][d])/nr;if(d<bands){sa+=a[d];sb+=b[d];}}
 if(!std::isfinite(sa)||!std::isfinite(sb))throw std::invalid_argument("section flux sum overflow");
 SectionEvidence e{{t-width,t},{t,t+width},nl,nr,.5*(std::log(b[bands]+1e-12)-std::log(a[bands]+1e-12)),std::log(sb+1e-12)-std::log(sa+1e-12),0.,sa>1e-10&&sb>1e-10};
 if(e.spectrum_available){for(std::size_t d=0;d<bands;++d)e.spectral_distance+=std::abs(a[d]/sa-b[d]/sb)/2.;}out.push_back(e);}
 if(run.decoded.end-width-t<step)break;
 t=checked_add(t,step);
 }
 }poll.check();return out;
}
} // namespace
