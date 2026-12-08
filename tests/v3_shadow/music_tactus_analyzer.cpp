// Public synthetic development only: fixed PCM16LE stdin, no labels or path.
#include "rhythm_tactus_research.hpp"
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
 ShadowSession session(rate,1,frames);session.push(0,pcm.data(),pcm.size());const auto r=session.finish();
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
 std::optional<smart_tempo::rhythm_tactus_research::Preference> preference;
 if(d.reason=="spectral_cover_grid_conflict"){
  // Same original extractor on the same PCM. No oracle input.
  Extractor ex(rate,1);ex.push(0,pcm.data(),pcm.size());const auto raw=ex.finish();
  preference=smart_tempo::rhythm_tactus_research::prefer(r,raw.runs.at(0));
 }
 if(preference){
  const auto& p=*preference;
  std::cout<<"PREFERENCE "<<p.view<<' '<<p.source.analysis<<' '<<p.source.serial<<' '<<p.bpm<<'\n';
 }else std::cout<<"PREFERENCE NONE\n";
 std::cout<<"COMPLETE "<<frames<<'\n';
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
