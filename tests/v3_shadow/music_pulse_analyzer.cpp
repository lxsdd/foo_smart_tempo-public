// Public synthetic development only: fixed PCM16LE stdin, no labels or path.
#include "rhythm_pulse_research.hpp"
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
 smart_tempo::rhythm_pulse_research::Assessment pulse,strict;
 using smart_tempo::rhythm_pulse_research::SectionCandidate;
 std::vector<SectionCandidate> sections;
 std::optional<Identity> section_choice;
 ShadowSession session(rate,1,frames);session.push(0,pcm.data(),pcm.size());
 const auto r=session.finish([&](const ShadowResult& captured,const FeatureRun& raw,GlobalMeasurements& measured,const Checkpoint& checkpoint){
  pulse=smart_tempo::rhythm_pulse_research::assess(captured,raw,checkpoint,&measured);
  strict=smart_tempo::rhythm_pulse_research::qualify(pulse,captured,checkpoint,&measured);
  const auto& d=captured.decision;
  if(d.source){
   const auto& v=captured.views.at(d.view);
   const auto span=v.global.observations.at(0).decoded;
   if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::logic_error("section extent");
   const auto weights=smart_tempo::rhythm_pulse_research::weighted_events(v.global.onsets.at(0),raw,rate,checkpoint);
   auto& board=measured.board(d.view,checkpoint);
   for(const auto& p:v.global.pulses){
    (void)board.get(p,checkpoint);
    sections.push_back({p.id,p.bpm,smart_tempo::rhythm_pulse_research::section_profile(p,weights,span,rate,checkpoint)});
   }
   section_choice=smart_tempo::rhythm_pulse_research::section_preference(sections,*d.source,rate,checkpoint);
  }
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
 if(pulse.preference){
  const auto& p=*pulse.preference;
  std::cout<<"PULSE 4 "<<p.source.analysis<<' '<<p.source.serial<<' '<<p.bpm<<'\n';
 }else std::cout<<"PULSE NONE\n";
 if(pulse.layers){
  const auto& p=*pulse.layers;
  std::cout<<"LAYERS 4 "<<p.a.analysis<<' '<<p.a.serial<<' '<<p.bpm_a<<" 4 "<<p.b.analysis<<' '<<p.b.serial<<' '<<p.bpm_b<<'\n';
 }else std::cout<<"LAYERS "<<(pulse.unresolved_layers?"UNRESOLVED":"NONE")<<'\n';
 if(strict.preference){
  const auto& p=*strict.preference;
  std::cout<<"STRICT_PULSE 4 "<<p.source.analysis<<' '<<p.source.serial<<' '<<p.bpm<<'\n';
 }else std::cout<<"STRICT_PULSE NONE\n";
 if(strict.layers){
  const auto& p=*strict.layers;
  std::cout<<"STRICT_LAYERS 4 "<<p.a.analysis<<' '<<p.a.serial<<' '<<p.bpm_a<<" 4 "<<p.b.analysis<<' '<<p.b.serial<<' '<<p.bpm_b<<'\n';
 }else std::cout<<"STRICT_LAYERS "<<(strict.unresolved_layers?"UNRESOLVED":"NONE")<<'\n';
 if(section_choice){
  const auto it=std::find_if(sections.begin(),sections.end(),[&](const SectionCandidate& c){return c.source==*section_choice;});
  if(!d.source||it==sections.end()||it->source==*d.source)throw std::logic_error("section preference provenance");
  std::cout<<"SECTION_PREFERENCE "<<d.view<<' '<<it->source.analysis<<' '<<it->source.serial<<' '<<it->bpm<<'\n';
 }else std::cout<<"SECTION_PREFERENCE NONE\n";
 for(const auto& entry:sections)for(const auto& b:entry.bins)
  std::cout<<"SECTION "<<d.view<<' '<<entry.source.analysis<<' '<<entry.source.serial<<' '
   <<b.span.begin<<' '<<b.span.end<<' '<<b.observed<<' '<<b.matched<<' '<<b.weighted_matched<<' '
   <<b.total<<' '<<b.matched_energy<<' '<<b.peak<<' '<<b.first<<' '<<b.last<<'\n';
 std::cout<<"COMPLETE "<<frames<<'\n';
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
