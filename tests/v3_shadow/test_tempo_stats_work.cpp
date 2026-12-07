#include "rhythm_contract.hpp"
#include <cstring>
#include <iostream>
#include <random>
using namespace smart_tempo::rhythm_r0;
// Original pre-G3 interval and coverage arithmetic, kept as a regression oracle.
TempoStats reference(const Hypothesis& h,const Coverage& c,std::uint32_t rate){
 validate_coverage(c);
 if(!rate||!c.unique_frames||h.segments.empty())throw std::invalid_argument("no supported tempo");
 std::vector<double> intervals;Frame duration=0,previous=0;bool first=true;
 for(const auto& seg:h.segments){const auto& b=seg.beats;
  if(b.size()<2||(!first&&b.front()<=previous)||!covered(c,b.front(),b.back()))throw std::invalid_argument("unsupported segment");
  for(std::size_t i=1;i<b.size();++i){if(b[i]<=b[i-1])throw std::invalid_argument("unordered beat times");intervals.push_back(static_cast<double>(b[i]-b[i-1]));}
  duration=checked_add(duration,b.back()-b.front());previous=b.back();first=false;
 }
 double med=quantile(intervals,.5);std::vector<double> dev;
 for(double d:intervals)dev.push_back(std::abs(d/med-1.0));
 return {60.0*rate*static_cast<double>(intervals.size())/static_cast<double>(duration),60.0*rate/med,quantile(dev,.9),static_cast<double>(duration)/static_cast<double>(c.unique_frames),duration,intervals.size()};
}
bool bits(double a,double b){return std::memcmp(&a,&b,sizeof(double))==0;}
bool same(const TempoStats& a,const TempoStats& b){return bits(a.mean_rate_bpm,b.mean_rate_bpm)&&bits(a.median_interval_bpm,b.median_interval_bpm)&&bits(a.p90_relative_interval_deviation,b.p90_relative_interval_deviation)&&bits(a.covered_interval_fraction,b.covered_interval_fraction)&&a.supported_frames==b.supported_frames&&a.interval_count==b.interval_count;}
int main(){
 unsigned pass=0,fail=0;
 auto check=[&](bool ok,const char* name){ok?++pass:++fail;if(!ok)std::cerr<<"FAIL "<<name<<'\n';};
 auto compare=[&](const Hypothesis& h,const Coverage& c,unsigned rate){const auto want=reference(h,c,rate);check(same(tempo_stats(h,c,rate),want),"bitwise original stats");unsigned calls=0;check(same(tempo_stats(h,c,rate,[&]{++calls;}),want)&&calls>0,"checkpointed bitwise original stats");};
 auto reject=[&](const Hypothesis& h,const Coverage& c,unsigned rate){bool a=false,b=false;try{(void)tempo_stats(h,c,rate);}catch(const std::invalid_argument&){a=true;}try{(void)reference(h,c,rate);}catch(const std::invalid_argument&){b=true;}check(a&&b,"both reject invalid support");};
 std::mt19937_64 rng(0x53544733);
 for(unsigned trial=0;trial<1000;++trial){
  std::vector<Span> spans;Hypothesis h{};Frame start=0;
  for(unsigned s=0,n=1+rng()%30;s<n;++s){
   spans.push_back({start,start+100000});
   if(rng()%3||h.segments.empty()){
    Frame t=start+rng()%100;for(unsigned g=0,count=1+rng()%3;g<count;++g){
     BeatSegment seg{{t}};for(unsigned i=0,k=1+rng()%20;i<k;++i){t+=1+rng()%500;seg.beats.push_back(t);}h.segments.push_back(std::move(seg));t+=1+rng()%100;
    }
   }
   start+=100001+rng()%1000;
  }
  compare(h,coverage(spans,start),8000+static_cast<unsigned>(rng()%184001));
 }
 const auto c=coverage({{0,10},{20,40},{50,60}},60);
 const Hypothesis h{{1,1},{},{{{20,22}},{{25,39}},{{50,59}}}};
 compare(h,c,48000);
 auto bad=h;bad.segments[0].beats={10,20};reject(bad,c,48000);
 bad=h;bad.segments[0].beats={19,22};reject(bad,c,48000);
 bad=h;bad.segments[1].beats={25,40};reject(bad,c,48000);
 bad=h;bad.segments[2].beats={50,60};reject(bad,c,48000);
 bad=h;bad.segments[1].beats={25,24};reject(bad,c,48000);
 bad=h;bad.segments[1].beats={25,30,30,39};reject(bad,c,48000);
 bad=h;bad.segments[1].beats={22,30};reject(bad,c,48000);
 bad=h;bad.segments[0].beats.clear();reject(bad,c,48000);
 bad=h;bad.segments[2].beats={60,61};reject(bad,c,48000);
 bad=h;bad.segments[1].beats={25};reject(bad,c,48000);
 auto malformed=c;--malformed.unique_frames;reject(h,malformed,48000);reject(h,c,0);
 const auto max=std::numeric_limits<Frame>::max();
 compare({{1,1},{},{{{0,1,max-1}}}},coverage({{0,max}},max),std::numeric_limits<std::uint32_t>::max());
 compare({{1,1},{},{{{max-10,max-1}}}},coverage({{max-10,max}},max),1);
 // Long varied intervals exercise both sorts, interval gathering and dispersion.
 Hypothesis long_h{};long_h.segments.push_back({{0}});auto& beats=long_h.segments.back().beats;
 for(unsigned i=0;i<4096;++i)beats.push_back(beats.back()+1+(i*137u)%997);
 const auto long_c=coverage({{0,beats.back()+1}},beats.back()+1);const auto original=beats;
 const auto want=reference(long_h,long_c,48000);unsigned calls=0;
 check(same(tempo_stats(long_h,long_c,48000,[&]{++calls;}),want)&&calls>32,"long statistics checkpoints preserve every field");
 struct Cancelled{};
 for(unsigned at:{1u,3u,5u,calls/2,calls-1,calls}){
  unsigned seen=0;bool stopped=false;try{(void)tempo_stats(long_h,long_c,48000,[&]{if(++seen==at)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
  check(stopped&&seen==at,"cancel statistics at real work boundary");
  check(beats==original&&same(tempo_stats(long_h,long_c,48000),want),"cancel preserves original beat evidence");
 }
 std::vector<Span> spans;for(Frame i=0;i<2048;++i)spans.push_back({2*i,2*i+1});const auto many=coverage(spans,4096);
 unsigned seen=0;bool stopped=false;try{validate_coverage(many,[&]{if(++seen==4)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
 check(stopped&&seen==4,"cancel inside coverage validation");
 validate_coverage(many);
 std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;
}
