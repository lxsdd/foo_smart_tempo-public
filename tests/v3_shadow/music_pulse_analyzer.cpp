// Public synthetic development only: fixed PCM16LE stdin, no labels or path.
#include "rhythm_pulse_research_receipt.hpp"
#include <iostream>
#include <iomanip>
#include <locale>
#include <set>
using namespace smart_tempo::rhythm_r5f;
int main(){try{
 constexpr unsigned rate=16000, frames=rate*24;
 std::vector<unsigned char> bytes(frames*2);
 if(!std::cin.read(reinterpret_cast<char*>(bytes.data()),bytes.size())||
    std::cin.peek()!=std::char_traits<char>::eof()||std::cin.bad())
  throw std::invalid_argument("PCM extent");
 std::vector<float> pcm(frames);
 for(unsigned i=0;i<frames;++i){int q=int(bytes[2*i])+(int(bytes[2*i+1])<<8);if(q>=32768)q-=65536;pcm[i]=float(q)/32768;}
 smart_tempo::rhythm_pulse_research::ResearchEvidence evidence;
 smart_tempo::rhythm_pulse_research::AssessmentTrace trace;
 std::optional<smart_tempo::rhythm_pulse_research::LayerTrial> trial;
 ShadowSession session(rate,1,frames);session.push(0,pcm.data(),pcm.size());
 const auto r=session.finish([&](const ShadowResult& captured,const FeatureRun& raw,GlobalMeasurements& measured,const Checkpoint& checkpoint){
  evidence=smart_tempo::rhythm_pulse_research::collect_research(captured,raw,measured,checkpoint,&trace);
  trial=smart_tempo::rhythm_pulse_research::resolve_conflicts(captured,raw,measured,evidence.pulse,evidence.strict,trace,checkpoint);
 });
 if(!r.complete||r.decoded!=frames||r.views.size()!=8)throw std::logic_error("incomplete engine result");
 std::cout.imbue(std::locale::classic());std::cout<<std::setprecision(17);
 const auto& d=r.decision;
 if(d.source){const auto* p=selected(r.views.at(d.view));
  if(!p||!(p->id==*d.source)||p->bpm!=d.bpm)throw std::logic_error("terminal provenance");
  std::cout<<"SELECT "<<d.view<<' '<<d.source->analysis<<' '<<d.source->serial<<' '<<d.bpm<<' '<<d.reason<<'\n';
 }else{if(d.bpm!=0)throw std::logic_error("held scalar");std::cout<<"HOLD "<<d.reason<<'\n';}
 std::set<std::pair<std::uint64_t,std::uint64_t>> ids;
 for(const auto& v:r.views)for(const auto& p:v.global.pulses){
  if(!std::isfinite(p.bpm)||!ids.emplace(p.id.analysis,p.id.serial).second)throw std::logic_error("candidate provenance");
  std::cout<<"CANDIDATE "<<v.index<<' '<<p.id.analysis<<' '<<p.id.serial<<' '<<p.bpm<<'\n';
 }
 const auto preference=r.tactus?r.tactus->preference:std::nullopt;
 if(preference){
  const auto& p=*preference;
  std::cout<<"PREFERENCE "<<p.view<<' '<<p.source.analysis<<' '<<p.source.serial<<' '<<p.bpm<<'\n';
 }else std::cout<<"PREFERENCE NONE\n";
 smart_tempo::rhythm_pulse_research::write_research_rows(std::cout,r,evidence);
 auto write_trace=[&](const auto& t,const char* prefix){
 std::cout<<prefix<<"FATE_ROUTE "<<t.route<<' '<<t.strict<<' ';
 if(t.winner)std::cout<<t.winner->analysis<<' '<<t.winner->serial;else std::cout<<"NONE";
 std::cout<<'\n';
 for(const auto& f:t.candidates){
  std::cout<<prefix<<"FATE 4 "<<f.source.analysis<<' '<<f.source.serial<<' '<<f.bpm<<' '<<f.gate;
  if(f.measured)std::cout<<' '<<f.measured->occupancy<<' '<<f.measured->phase_coherence<<' '<<f.measured->event_fraction;else std::cout<<" - - -";
  if(f.energy)std::cout<<' '<<f.energy->score[0]<<' '<<f.energy->score[1];else std::cout<<" - -";
  std::cout<<'\n';
 }
 };
 write_trace(trace,"");
 if(!trial)std::cout<<"LAYER_TRIAL NONE\n";
 else{
  auto id=[](const auto& p){if(p)std::cout<<p->source.analysis<<' '<<p->source.serial;else std::cout<<"0 0";};
  std::cout<<"LAYER_TRIAL ";id(trial->energy);std::cout<<' ';id(trial->strict);std::cout<<' ';id(trial->guarded);std::cout<<' '<<trace.conflicts.size()<<'\n';
  write_trace(trial->trace,"TRY_");
  for(const auto& x:trial->edges){
   const auto& e=x.edge;
   std::cout<<"LAYER_EDGE "<<e.a.analysis<<' '<<e.a.serial<<' '<<e.b.analysis<<' '<<e.b.serial<<' '<<e.numerator<<' '<<e.denominator
    <<' '<<e.measured<<' '<<e.distinct;
   if(x.regions)std::cout<<' '<<x.regions->first<<' '<<x.regions->second;else std::cout<<" - -";
   std::cout<<' '<<x.scores.size();
   for(const auto& q:x.scores)std::cout<<' '<<q.first<<' '<<q.second;
   std::cout<<'\n';
  }
 }
 std::cout<<"COMPLETE "<<frames<<'\n';
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
