// R01/R02 isolated research: real feature and PCM kernel, no product policy.
#define ST3_TRIAL_PHASE
#define ST3_PREVIEW_REFINED_CLOCK 1
#define ST3_TRIAL_ONSETS
#include "rhythm_periodicity.hpp"
#include <iostream>
#include <random>
using namespace smart_tempo::rhythm_r1;
namespace {
constexpr unsigned sr=16000;
unsigned passed=0;
void require(bool ok,const char* why){if(!ok)throw std::runtime_error(why);++passed;}
const Pulse* near(const ResearchResult& r,double bpm){
 const Pulse* p=nullptr;for(const auto& q:r.pulses)if(std::abs(q.bpm-bpm)<=.2&&(!p||std::abs(q.bpm-bpm)<std::abs(p->bpm-bpm)))p=&q;return p;
}
void click(std::vector<float>& x,Frame pos,double amp){
 for(unsigned j=0;j<512&&pos+j<x.size();++j){
  double wave=std::exp(-5.*j/512)*(.72*std::sin(2*pi*145*j/sr)+.27*std::sin(2*pi*1550*j/sr));
  x[pos+j]=float(std::round(32767*amp*wave)/32768.);
 }
}
ResearchResult pcm_board(const std::vector<float>& x,std::size_t chunk){
 Extractor e(sr,1);for(std::size_t i=0;i<x.size();i+=chunk)e.push(i,x.data()+i,std::min(chunk,x.size()-i));
 return analyze(e.finish());
}
void phase_controls(){
 const Checkpoint none;WorkPoll poll(none);
 std::mt19937 rng(12065);
 for(unsigned n:{4,63,64,65,66,128,129,257})for(unsigned mode=0;mode<5;++mode){
  std::vector<Event> ev;
  for(unsigned i=0;i<n;++i){
   const Frame t=3200+Frame(i)*4000+(mode==3?rng()%701:0);
   const double w=mode==0?1.:mode==1?(i%2?.8:.2):mode==2?(i%2?.2:.8):double(1+rng()%100)/100;
   ev.push_back({t,w,{}});
  }
  for(double period:{7993.,8000.,8011.,12007.}){
   auto fit=frontend_trial::fit_phase(ev,period,poll);double best=-1;
   bool real=false;
   for(const auto& a:ev){
    const double p=std::fmod(double(a.frame-ev.front().frame),period);
    best=std::max(best,frontend_trial::phase_score(ev,period,p,poll));real|=fit.phase==p;
   }
   require(real,"invented phase anchor");
   require(std::abs(fit.score-best)<=1e-9*std::max(1.,best),"circular phase full-search mismatch");
  }
 }
 for(unsigned n:{64,65,66,128,129})for(bool loud_first:{false,true}){
  std::vector<float> x(std::size_t((.2+n*.25)*sr));
  std::vector<Frame> strong;
  for(unsigned i=0;i<n;++i){Frame p=3200+4000*i;bool loud=(i%2==0)==loud_first;click(x,p,loud?.72:.16);if(loud)strong.push_back(p);}
  auto r=pcm_board(x,x.size());const auto* p=near(r,120);
  require(p!=nullptr,"120 BPM candidate absent");
  require(p->matched.size()==strong.size(),"strong phase event count");
  for(std::size_t i=0;i<strong.size();++i)
   require(std::abs(double(p->matched[i])-double(strong[i]))<=400,"weak phase alias");
  auto chunked=pcm_board(x,4093);const auto* q=near(chunked,120);
  require(q&&q->id==p->id&&q->bpm==p->bpm&&q->matched==p->matched,"chunk phase changed");
 }
 std::vector<Event> many;for(unsigned i=0;i<1000;++i)many.push_back({Frame(i)*81,1.,{}});
 unsigned checks=0;const Checkpoint cancel=[&]{if(++checks>=3)throw std::runtime_error("cancel");};
 WorkPoll interrupted(cancel);bool stopped=false;
 try{(void)frontend_trial::fit_phase(many,8000.,interrupted);}catch(const std::runtime_error&){stopped=true;}
 require(stopped,"phase cancellation not observed");
}
void refined_clock_controls(){
 const Checkpoint none;WorkPoll poll(none);
 std::vector<Event> ev;
 std::vector<Frame> all;
 for(unsigned i=0;i<400;++i){
  auto t=Frame(3700+std::llround(i*60.*sr/136.));
  ev.push_back({t,1.,{}});all.push_back(t);
 }
 const double period=60.*sr/136.;
 const auto coarse=frontend_trial::fit_phase(ev,period+6.,poll);
 const auto refined=frontend_trial::fit_phase(ev,period,poll);
 std::vector<Frame> partial;
 for(auto t:all){
  const auto pos=(double(t-all.front())-coarse.phase)/(period+6.);
  if(std::abs(pos-std::round(pos))<=.12)partial.push_back(t);
 }
 require(partial.size()>3&&partial.size()<ev.size(),"coarse clock must lose support in this control");
 auto before=partial;double score=coarse.score;
 require(frontend_trial::confirm_refined_clock(ev,period,score,partial,poll)&&partial==all&&score==refined.score,
         "recover every original onset at the measured refined period");
 require(!frontend_trial::confirm_refined_clock(ev,period,score,partial,poll)&&partial==all,
         "complete support stays intact");
 for(int k=0;k<4;++k){
  auto altered=ev;
  if(k==0)altered.erase(altered.begin()+160);
  if(k==1)altered.insert(altered.begin()+160,{all[160]-1500,1.,{}});
  if(k==2)for(unsigned j=200;j<altered.size();++j)altered[j].frame+=2000;
  partial=before;score=k==3?refined.score:coarse.score;
  const auto previous=score;
  require(!frontend_trial::confirm_refined_clock(altered,period,score,partial,poll)&&
          before==partial&&previous==score,"no completion over gaps, fills, phase changes or tied evidence");
 }
 unsigned checks=0;
 const Checkpoint stop=[&]{if(++checks==3)throw std::runtime_error("cancel");};
 WorkPoll cancel(stop);bool stopped=false;partial=before;score=coarse.score;
 try{frontend_trial::confirm_refined_clock(ev,period,score,partial,cancel);}
 catch(const std::runtime_error&){stopped=true;}
 require(stopped&&before==partial&&score==coarse.score,"cancelled refinement must leave the original evidence intact");
 // Exercise the emitted pulse as well as the anchor fit. The original
 // histogram loses part of this clock, but all 400 clicks are observed.
 std::vector<float> audio(static_cast<std::size_t>((.4+400*60./136.)*sr));
 for(unsigned i=0;i<400;++i)click(audio,Frame(std::llround(sr*(.2+i*60./136.))),.72);
 const auto board=pcm_board(audio,4093);
 const auto* pulse=near(board,136.);
 require(board.onsets.at(0).size()==400&&pulse&&pulse->matched.size()==400&&pulse->event_support==1.,
         "event support must count the final matches, not the initial lag fit");
}
void interrupted_clock_controls(){
 const Checkpoint none;WorkPoll poll(none);
 const auto train=[](unsigned first,unsigned shift,unsigned period){
  std::vector<Event> ev;
  for(unsigned i=0;i<first;++i)ev.push_back({200+8000*i,1.,{}});
  for(unsigned i=0;i<20;++i)ev.push_back({136200+shift+period*i,1.,{}});
  return ev;
 };
 const auto fit=[&](const std::vector<Event>& ev){
  return frontend_trial::interrupted_clock(ev,8010.,sr,80,poll);
 };
 const auto restarted=fit(train(12,1540,8000));
 require(restarted.period==8000.&&!restarted.changed,"phase reset must not bias the measured slope");
 const auto changed=fit(train(12,1540,7800));
 require(changed.changed&&changed.period==0.,"two supported tempos cannot be averaged");
 const auto unchanged=[&](const std::vector<Event>& ev){
  const auto r=fit(ev);return !r.changed&&r.period==0.;
 };
 require(unchanged(train(12,0,8000))&&unchanged(train(12,160,8000)),
         "keep original fit when phase agrees within timestamp precision");
 require(unchanged(train(7,1540,7800)),"short section cannot decide tempo");
 auto missing=train(12,1540,7800);missing.erase(missing.begin()+19);
 require(unchanged(missing),"a skipped attack is not a continuous clock");
 auto shifted=train(12,1540,7800);shifted[5].frame+=360;
 require(unchanged(shifted),"irregular attacks cannot establish a second tempo");
 auto invalid=train(12,1540,8000);invalid[5].frame=invalid[4].frame;
 require(unchanged(invalid),"duplicate timestamps cannot supply a second slope");
}
void onset_controls(){
 for(double bpm:{90.,120.}){
  const unsigned n=unsigned(std::ceil((24.-.2)*bpm/60.));
  for(int spike:{-1,0,11,int(n)-1}){
   std::vector<float> x(24*sr);
   for(unsigned k=0;k<n;++k)click(x,Frame(std::llround(sr*(.2+k*60./bpm))),int(k)==spike?.92:.018);
   auto r=pcm_board(x,x.size());const auto* p=near(r,bpm);
   require(r.onsets.at(0).size()>=n-2,"lost weak rhythm after outlier");
   require(p&&p->matched.size()>=n-2,"global measured candidate absent after outlier");
   auto q=pcm_board(x,4093);const auto* other=near(q,bpm);
   require(other&&other->id==p->id&&other->bpm==p->bpm&&other->matched==p->matched,"chunk onset changed");
   for(auto frame:p->matched)require(std::any_of(r.onsets.at(0).begin(),r.onsets.at(0).end(),[&](const Event& e){return e.frame==frame;}),"unobserved onset");
  }
  std::vector<float> isolated(24*sr);click(isolated,Frame(11*60.*sr/bpm),.92);
  auto r=pcm_board(isolated,4093);require(!near(r,bpm),"isolated impulse became rhythm");
  std::fill(isolated.begin(),isolated.end(),0.f);
  auto silent=pcm_board(isolated,4093);require(silent.pulses.empty()&&silent.onsets.at(0).empty(),"silence became rhythm");
 }
}
}
int main(){try{phase_controls();refined_clock_controls();interrupted_clock_controls();onset_controls();std::cout<<"TOTAL "<<passed<<" PASS / 0 FAIL\n";return 0;}
catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
