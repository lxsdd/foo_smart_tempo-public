#include "rhythm_tactus_research.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_tactus_research;
int main(){unsigned n=0;
 auto check=[&](bool ok,const char* name){if(!ok)throw std::runtime_error(name);++n;std::cout<<"PASS "<<name<<'\n';};
 const unsigned rate=16000;FeatureRun raw{{0,rate*24},{}};
 Pulse fast{{1,2},{1,1},240,1,1,1,{}};
 // Exact observed alternating cells. These test the primitive, not audio
 // accuracy; the full matrix separately exercises original PCM extraction.
 for(unsigned i=0;i<96;++i){const Frame t=800+i*4000;fast.matched.push_back(t);raw.frames.push_back({t,{},i%2?.1:.8});}
 auto p=alternating_energy(fast,raw,rate);
 check(p&&p->phase==0&&p->events.size()==48&&p->pairs[0]==24&&p->pairs[1]==24,"repeated strong phase in both halves");
 auto flipped=raw;for(auto& x:flipped.frames)x.rms=1.-x.rms;
 p=alternating_energy(fast,flipped,rate);check(p&&p->phase==1&&p->events.front()==fast.matched[1],"opposite observed phase");
 auto flat=raw;for(auto& x:flat.frames)x.rms=.5;
 check(!alternating_energy(fast,flat,rate),"equal subdivisions abstain");
 auto switching=raw;for(auto& x:switching.frames)if(x.center>=12*rate)x.rms=1.-x.rms;
 check(!alternating_energy(fast,switching,rate),"cross-half phase reversal abstains");
 auto sparse=raw;sparse.frames.erase(sparse.frames.begin()+8,sparse.frames.end());
 check(!alternating_energy(fast,sparse,rate),"missing cycles do not create accents");
 auto bad=raw;bad.frames[0].rms=std::numeric_limits<double>::quiet_NaN();bool rejected=false;
 try{(void)alternating_energy(fast,bad,rate);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"nonfinite observed RMS rejected");
 Fusion f;check(!assess(f,{},rate,raw),"unrelated decisions unchanged");
 auto pairs=collect_energy_pairs(fast,raw,rate);
 check(pairs.size()==48,"all complete measured pairs retained");
 auto replay=replay_energy(fast,raw.decoded,rate,pairs);
 check(replay&&replay->phase==0&&replay->events.size()==48,"retained pairs reproduce phase");
 auto rejects=[&](auto fn,const char* name){bool rejected=false;try{fn();}catch(const std::invalid_argument&){rejected=true;}check(rejected,name);};
 auto forged=pairs;forged[0].b+=1;
 rejects([&]{(void)replay_energy(fast,raw.decoded,rate,forged);},"foreign matched frame rejected");
 forged=pairs;forged[1]=forged[0];
 rejects([&]{(void)replay_energy(fast,raw.decoded,rate,forged);},"duplicate pair rejected");
 forged=pairs;forged[0].y=std::numeric_limits<double>::quiet_NaN();
 rejects([&]{(void)replay_energy(fast,raw.decoded,rate,forged);},"nonfinite pair rejected");
 forged=pairs;forged[0].b=fast.matched[3];
 rejects([&]{(void)replay_energy(fast,raw.decoded,rate,forged);},"nonadjacent grid pair rejected");
 validate_assessment({},f,{},rate);
 f.status=Track::Status::ambiguous;f.reason="spectral_cover_grid_conflict";f.spectral_cover_conflict=SpectralCoverConflict{0,fast.id,{1,3},{1,4},{1,5}};
 rejects([&]{validate_assessment({},f,{},rate);},"omitted eligible assessment rejected");
 std::cout<<"TOTAL "<<n<<" PASS\n";
}
