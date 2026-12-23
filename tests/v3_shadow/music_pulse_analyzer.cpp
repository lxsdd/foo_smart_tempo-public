// Public synthetic development only: fixed PCM16LE stdin, no labels or path.
// Use the product support kernel for the phase comparison and its
// matched research controls. Other consumers retain the original R01 fit.
#ifdef ST3_TRIAL_PHASE
#define ST3_PREVIEW_REFINED_CLOCK 1
#endif
#include "rhythm_pulse_research_receipt.hpp"
#include "rhythm_grid_research.hpp"
#include "rhythm_grid_terminal_trial.hpp"
#include "rhythm_preview.hpp"
#ifdef ST3_TRIAL_LATE
#include "rhythm_late_selection.hpp"
#include "rhythm_pause_trial.hpp"
#include "rhythm_pause_conflict.hpp"
#include "rhythm_stationary_floor.hpp"
#endif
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
 smart_tempo::rhythm_grid_research::GridEvidence grid;
 smart_tempo::rhythm_grid_terminal_trial::Decision terminal_grid;
#ifdef ST3_TRIAL_LATE
 smart_tempo::rhythm_late_selection::Trial late;
 smart_tempo::rhythm_pause_trial::Trial pause;
 smart_tempo::rhythm_pause_conflict::Report active_conflict;
#ifdef ST3_TRIAL_ROLE_CONTEXT
 smart_tempo::rhythm_pause_conflict::RoleGuard role_guard;
#else
 std::optional<smart_tempo::rhythm_stationary_floor::Witness> floor;
 smart_tempo::rhythm_preview::Decision preview;
 bool floor_tested=false;
 std::size_t floor_residual=0;
#endif
#endif
 // Portable-only direct comparisons; the original engine and P9 guard are unchanged.
 ShadowSession session(rate,1,frames);session.push(0,pcm.data(),pcm.size());
 const auto r=session.finish([&](const ShadowResult& captured,const FeatureRun& raw,GlobalMeasurements& measured,const Checkpoint& checkpoint){
  evidence=smart_tempo::rhythm_pulse_research::collect_research(captured,raw,measured,checkpoint,&trace);
#ifdef ST3_TRIAL_LATE
  late=smart_tempo::rhythm_late_selection::collect(captured,raw,measured,evidence,checkpoint);
#ifdef ST3_TRIAL_ROLE_CONTEXT
  pause=smart_tempo::rhythm_pause_trial::collect(captured,raw,measured,evidence,checkpoint);
#else
  pause=smart_tempo::rhythm_pause_trial::collect(captured,raw,measured,evidence,checkpoint,true);
  // Same complete raw features, no additional decoder, no event removal.
  // This witness is not fed into pause selection or preview composition.
  floor_tested=!captured.decision.source&&captured.decision.reason=="base_unchanged"&&pause.gaps.empty();
  if(floor_tested){
   WorkPoll poll(checkpoint);poll.check();
   std::vector<double> rms;rms.reserve(raw.frames.size());
   for(const auto& f:raw.frames){poll.tick();rms.push_back(f.rms);}
   floor=smart_tempo::rhythm_stationary_floor::observe(rms,captured.rate,
      feature_geometry(captured.rate).hop,[&]{poll.tick();});
   if(floor){
    const auto lo=raw.frames.at(floor->begin).center,hi=raw.frames.at(floor->end).center;
    for(const auto& event:captured.views.at(4).global.onsets.at(0)){
     poll.tick();if(event.frame>=lo&&event.frame<hi)++floor_residual;
    }
   }
   poll.check();
  }
#endif
  active_conflict=smart_tempo::rhythm_pause_conflict::collect(captured,pause,measured,evidence,checkpoint);
#ifdef ST3_TRIAL_ROLE_CONTEXT
  role_guard=smart_tempo::rhythm_pause_conflict::compare_roles(captured,pause,evidence,checkpoint);
#endif
#endif
  grid=smart_tempo::rhythm_grid_research::collect(captured,raw,measured,evidence,std::move(trace),checkpoint);
  terminal_grid=smart_tempo::rhythm_grid_terminal_trial::collect(captured,raw,measured,evidence,grid,checkpoint);
#if defined(ST3_TRIAL_LATE) && !defined(ST3_TRIAL_ROLE_CONTEXT)
  preview=smart_tempo::rhythm_preview::compose(captured,evidence,terminal_grid,pause,checkpoint,&grid,&raw);
#endif
 });
 if(!r.complete||r.decoded!=frames||r.views.size()!=8)throw std::logic_error("incomplete engine result");
 std::cout.imbue(std::locale::classic());std::cout<<std::setprecision(17);
 const auto& d=r.decision;
 if(d.source){const auto* p=selected(r.views.at(d.view));
  if(!p||!(p->id==*d.source)||p->bpm!=d.bpm)throw std::logic_error("terminal provenance");
  std::cout<<"SELECT "<<d.view<<' '<<d.source->analysis<<' '<<d.source->serial<<' '<<d.bpm<<' '<<d.reason<<'\n';
 }else{if(d.bpm!=0)throw std::logic_error("held scalar");std::cout<<"HOLD "<<d.reason<<'\n';}
#if defined(ST3_TRIAL_LATE) && !defined(ST3_TRIAL_ROLE_CONTEXT)
 // R01 uses the exact product composition on this capture. Replay every
 // choice against the independent source-bound Python decision before scoring.
 std::cout<<"BASE_PARTIAL "<<(d.status==Track::Status::partial?1:0)<<'\n';
 std::cout<<"PREVIEW "<<smart_tempo::rhythm_preview::name(preview.route);
 if(preview.source)std::cout<<' '<<preview.view<<' '<<preview.source->analysis<<' '<<preview.source->serial<<' '<<preview.bpm;
 else std::cout<<" HOLD";
 std::cout<<'\n';
 // Keep the historical scalar/HOLD ledger intact. Check the actual
 // terminal pair, not just the earlier strict-layer proposal.
 std::cout<<"PREVIEW_PAIR ";
 if(preview.layers){
  if(preview.source)throw std::logic_error("simultaneous scalar and pair");
  const auto& pair=*preview.layers;
  std::cout<<pair.a.analysis<<' '<<pair.a.serial<<' '<<pair.bpm_a<<' '
           <<pair.b.analysis<<' '<<pair.b.serial<<' '<<pair.bpm_b;
 }else std::cout<<"NONE";
 std::cout<<'\n';
 std::cout<<"FLOOR_WITNESS ";
 if(!floor_tested)std::cout<<"SKIP";
 else if(!floor)std::cout<<"NONE";
 else std::cout<<"FOUND "<<floor->begin<<' '<<floor->end<<' '<<floor->peak<<' '<<floor->median<<' '
               <<floor->mad<<' '<<floor->left<<' '<<floor->right<<' '<<floor_residual;
 std::cout<<'\n';
#endif
 std::set<std::pair<std::uint64_t,std::uint64_t>> ids;
 for(const auto& v:r.views)for(const auto& p:v.global.pulses){
  if(!std::isfinite(p.bpm)||!ids.emplace(p.id.analysis,p.id.serial).second)throw std::logic_error("candidate provenance");
  std::cout<<"CANDIDATE "<<v.index<<' '<<p.id.analysis<<' '<<p.id.serial<<' '<<p.bpm<<'\n';
 }
#ifdef ST3_TRIAL_LATE
 // The preview also compares simultaneous clocks without a pause.
 // Preserve the R03 active-only scope and the original active ledger.
 bool need_frames=active_conflict.active;
#ifndef ST3_TRIAL_ROLE_CONTEXT
 // R01 diagnostic: include unresolved clocks for the post-decision bass trial.
 need_frames=true;
#endif
 if(need_frames)for(const auto& v:r.views){
  const auto& events=v.global.onsets.at(0);
  std::cout<<"SPECTRAL_VIEW "<<v.index<<' '<<events.size();
  for(const auto& e:events)std::cout<<' '<<e.frame;
  std::cout<<'\n';
  for(const auto& p:v.global.pulses){
   std::cout<<"SPECTRAL_MATCH "<<v.index<<' '<<p.id.analysis<<' '<<p.id.serial<<' '<<p.matched.size();
   for(auto t:p.matched)std::cout<<' '<<t;
   std::cout<<'\n';
  }
 }
#endif
 const auto preference=r.tactus?r.tactus->preference:std::nullopt;
 if(preference){
  const auto& p=*preference;
  std::cout<<"PREFERENCE "<<p.view<<' '<<p.source.analysis<<' '<<p.source.serial<<' '<<p.bpm<<'\n';
 }else std::cout<<"PREFERENCE NONE\n";
 smart_tempo::rhythm_pulse_research::write_research_rows(std::cout,r,evidence);
 smart_tempo::rhythm_grid_research::write_grid_rows(std::cout,r,grid);
 smart_tempo::rhythm_grid_terminal_trial::write(std::cout,terminal_grid);
#ifdef ST3_TRIAL_LATE
 smart_tempo::rhythm_pause_trial::write(std::cout,pause,r.views.at(4).global.onsets.at(0));
 smart_tempo::rhythm_pause_conflict::write(std::cout,active_conflict,r.views.at(4).global.onsets.at(0));
 smart_tempo::rhythm_late_selection::write(std::cout,late);
#ifdef ST3_TRIAL_ROLE_CONTEXT
 smart_tempo::rhythm_pause_conflict::write_roles(std::cout,role_guard);
#endif
#endif
 std::cout<<"COMPLETE "<<frames<<'\n';
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
