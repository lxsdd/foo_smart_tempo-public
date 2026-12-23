#include "rhythm_pulse_research.hpp"
#include "rhythm_single_grid_role.hpp"
#include "rhythm_grid_terminal_trial.hpp"
#include "rhythm_preview.hpp"
#include "rhythm_stationary_floor.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_pulse_research;
int main(){unsigned n=0;
 auto check=[&](bool ok,const char* name){if(!ok)throw std::runtime_error(name);++n;std::cout<<"PASS "<<name<<'\n';};
 const unsigned rate=16000;const Span span{0,rate*24};
 Pulse fast{{1,2},{1,1},240,1,1,1,{}},slow{{1,3},{1,1},120,1,1,1,{}};
 std::vector<WeightedEvent> events;
 for(unsigned i=0;i<96;++i){const Frame t=800+i*4000;fast.matched.push_back(t);if(i%2==0)slow.matched.push_back(t);events.push_back({t,i%2?.1:.8});}
 auto a=support(fast,events,span,rate),b=support(slow,events,span,rate);
 check(a&&b&&b->score[0]>a->score[0]&&b->score[1]>a->score[1],"strong repeated cells outrank weak denser grid");
 const char* fate=nullptr;
 auto w=unique_winner({*a,*b},&fate);check(w&&w->source==slow.id&&std::string(fate)=="unique","original slower source preferred with actual gate");
 check(!unique_winner({},&fate)&&std::string(fate)=="no_support","empty competition trace");
 check(!unique_winner({{fast.id,240,{.8,.4}},{slow.id,120,{.4,.8}}},&fate)&&std::string(fate)=="half_change","opposing halves traced");
 check(!unique_winner({{fast.id,240,{.8,.8}},{slow.id,120,{.75,.75}}},&fate)&&std::string(fate)=="half_tie","actual competition gate traced");
 check(!unique_winner({{fast.id,240,{0.,0.}}},&fate)&&std::string(fate)=="zero_score","zero energy gate traced");
 for(auto& e:events)e.rms*=.1;
 auto scaled=support(slow,events,span,rate);
 check(scaled&&std::abs(scaled->score[0]-b->score[0])<1e-12,"uniform gain invariant");
 check(!unique_winner({{fast.id,240,{.8,.4}},{slow.id,120,{.4,.8}}}),"opposing halves abstain");
 check(!unique_winner({{fast.id,240,{.8,.8}},{slow.id,120,{.75,.75}}}),"competitive pulse margin abstains");
 auto gap=slow;gap.matched.erase(gap.matched.begin()+12,gap.matched.begin()+24);
 check(!support(gap,events,span,rate,{},&fate)&&std::string(fate)=="bins","missing sustained bin traced");
 check(!support(slow,{},span,rate,{},&fate)&&std::string(fate)=="half_energy","missing weighted energy traced");
 check(support(slow,events,span,rate,{},&fate)&&std::string(fate)=="admitted","actual energy admission traced");
 auto broken=events;broken[2].rms=std::numeric_limits<double>::quiet_NaN();bool rejected=false;
 try{(void)support(slow,broken,span,rate);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"nonfinite original observation rejected");
 const auto profile=section_profile(slow,events,span,rate);
 check(profile.size()==4&&profile[0].matched==12&&profile[0].observed==24&&profile[0].weighted_matched==12,
       "section profile retains observed and matched counts separately");
 const auto silence=section_profile(gap,{},span,rate);
 check(silence[1].observed==0&&silence[1].matched==0&&silence[1].total==0&&silence[1].first==0,
       "empty section has no fabricated beat or energy");
 const auto dense=section_profile(fast,events,span,rate);
 check(dense[1].observed==profile[1].observed&&dense[1].total==profile[1].total&&dense[1].matched>profile[1].matched,
       "same observed energy across alternative grids");
 const auto missing=section_profile(slow,{},span,rate);
 check(missing[0].matched==12&&missing[0].weighted_matched==0&&missing[0].total==0,
       "missing RMS is not observed energy");
 auto invalid=slow;invalid.matched.push_back(span.end);rejected=false;
 try{(void)section_profile(invalid,events,span,rate);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"section rejects foreign extent");
 rejected=false;try{(void)section_profile(slow,broken,span,rate);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"section rejects nonfinite energy");
 struct Cancelled{};bool cancelled=false;
 try{(void)section_profile(slow,events,span,rate,[]{throw Cancelled{};});}catch(const Cancelled&){cancelled=true;}
 check(cancelled,"section cancellation yields no partial profile");
 std::vector<SectionCandidate> choices{{fast.id,fast.bpm,dense},{slow.id,slow.bpm,profile}};
 auto prefer=section_preference(choices,fast.id,rate);
 check(prefer&&*prefer==slow.id,"observed section energy recommends actual slower source");
 check(!section_preference(choices,slow.id,rate),"correct original energy winner unchanged");
 auto uniform=events;for(auto& e:uniform)e.rms=.1;
 std::vector<SectionCandidate> even{{fast.id,fast.bpm,section_profile(fast,uniform,span,rate)},
                                    {slow.id,slow.bpm,section_profile(slow,uniform,span,rate)}};
 prefer=section_preference(even,slow.id,rate);
 check(prefer&&*prefer==fast.id,"same symmetric test can recommend faster measured source");
 auto sparse=choices;sparse[1].bins[1].weighted_matched=2;
 check(!section_preference(sparse,fast.id,rate),"sparse competitor cannot manufacture a winner");
 auto tied=choices;auto alias=tied[1];alias.source.serial+=100;tied.push_back(alias);
 check(!section_preference(tied,fast.id,rate),"distinct same-BPM competitors prevent unique recommendation");
 auto foreign=choices;foreign[1].bins[0].total+=.1;rejected=false;
 try{(void)section_preference(foreign,fast.id,rate);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"foreign observed section evidence rejected");
 cancelled=false;try{(void)section_preference(choices,fast.id,rate,[]{throw Cancelled{};});}catch(const Cancelled&){cancelled=true;}
 check(cancelled,"section arbitration cancellable");
 auto switched=events;
 for(auto& e:switched)if(e.frame>=span.end/2)e.rms=.1;
 std::vector<SectionCandidate> changing{{fast.id,fast.bpm,section_profile(fast,switched,span,rate)},
                                       {slow.id,slow.bpm,section_profile(slow,switched,span,rate)}};
 auto transition=section_transition(changing,fast.id,fast.id,rate);
 check(transition&&transition->early==slow.id&&transition->late==fast.id&&transition->boundary==span.end/2,
       "two repeated section winners expose chronological octave conflict");
 transition=section_transition(changing,slow.id,slow.id,rate);
 check(transition&&transition->early==slow.id&&transition->late==fast.id,"conflict is direction and incumbent independent");
 check(!section_transition(choices,fast.id,fast.id,rate),"consistent strong slower grid is not tempo change");
 check(!section_transition(even,slow.id,slow.id,rate),"consistent strong faster grid is not tempo change");
 auto one_bin=changing;
 one_bin[0].bins[2]=dense[2];one_bin[1].bins[2]=profile[2];
 check(!section_transition(one_bin,fast.id,fast.id,rate),"one isolated changed bin is not repeated change");
 auto sparse_change=changing;sparse_change[0].bins[1].weighted_matched=2;
 check(!section_transition(sparse_change,fast.id,fast.id,rate),"sparse evidence cannot assert tempo change");
 auto tied_change=changing;auto same=tied_change[1];same.source.serial+=100;tied_change.push_back(same);
 check(!section_transition(tied_change,fast.id,fast.id,rate),"ambiguous competitor cannot assert tempo change");
 check(!section_transition(changing,fast.id,Identity{1,99},rate),"unrelated active source cannot be vetoed");
 cancelled=false;try{(void)section_transition(changing,fast.id,fast.id,rate,[]{throw Cancelled{};});}catch(const Cancelled&){cancelled=true;}
 check(cancelled,"transition analysis cancels");
 ShadowResult r;FeatureRun raw{span,{}};
 auto none=assess(r,raw);check(!none.preference&&!none.layers&&!none.unresolved_layers,"unrelated incomplete capture unchanged");
 check(!separate_regions(1,1)&&separate_regions(1,2)&&separate_regions(3,1)&&!separate_regions(0,7),"distinct observed region witnesses required");
 auto exclusive=exclusive_matches(fast,slow);
 check(exclusive.size()==48&&exclusive.front()==fast.matched[1],"exclusive measured frame identity");
 View v{};check(!local_corroboration(slow,v,rate),"absent local windows abstain");
 auto q=qualify(none,r);
 check(!q.preference&&!q.layers,"strict arm preserves original abstention");
 auto scored=conflict_scores(choices[0],choices[1],rate);
 EdgeTrial edge{{fast.id,slow.id,3,2,true,false},std::make_pair(0u,1u),scored};
 check(guard_conflict(slow.id,edge),"positive exclusive region and all-section dominance");
 check(!guard_conflict(fast.id,edge)&&!guard_conflict(Identity{1,99},edge),"rival or foreign source not released");
 edge.regions=std::make_pair(2u,1u);
 check(!guard_conflict(slow.id,edge),"independently witnessed rival prevents release");
 edge.regions=std::make_pair(0u,0u);
 check(!guard_conflict(slow.id,edge),"missing rival witness alone is insufficient");
 edge.regions=std::make_pair(0u,1u);edge.scores[1]=std::make_pair(.8,.8);
 check(!guard_conflict(slow.id,edge),"one competing section prevents release");
 edge.scores.clear();check(!guard_conflict(slow.id,edge),"missing energy evidence prevents release");
 auto inconsistent=choices[1];inconsistent.bins[0].total+=.1;
 rejected=false;try{(void)conflict_scores(choices[0],inconsistent,rate);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"foreign shared energy rejected");
 auto sparse_conflict=choices[1];sparse_conflict.bins[0].weighted_matched=2;
 check(conflict_scores(choices[0],sparse_conflict,rate).empty(),"sparse rival cannot prove dominance");
 namespace roles=smart_tempo::rhythm_single_grid_role;
 auto role_profiles=[&](const std::vector<WeightedEvent>& e){const Checkpoint checkpoint{};WorkPoll poll(checkpoint);return std::make_pair(
     roles::profile(e,span.begin,span.end,fast.bpm,rate,poll,energy_cell_score),
     roles::profile(e,span.begin,span.end,slow.bpm,rate,poll,energy_cell_score));};
 auto uniform_role=role_profiles(uniform);
 check(!roles::changes(uniform_role.first,uniform_role.second),"uniform faster role unchanged");
 auto constant_role=role_profiles(events);
 check(!roles::changes(constant_role.first,constant_role.second),"constant accented slower role unchanged");
 auto role_switch=role_profiles(switched);
 check(roles::changes(role_switch.first,role_switch.second),"actual section-local phase fit exposes octave role switch");
 check(roles::changes(role_switch.second,role_switch.first),"role switch symmetric");
 auto phase_reset=events;
 for(std::size_t i=48;i<phase_reset.size();++i)phase_reset[i].rms=i%2?.8:.1;
 auto phase_only=role_profiles(phase_reset);
 check(!roles::changes(phase_only.first,phase_only.second),"phase reset alone is not octave change");
 auto reverse_switch=uniform;
 for(std::size_t i=48;i<reverse_switch.size();++i)reverse_switch[i].rms=i%2?.8:.1;
 auto opposite=role_profiles(reverse_switch);
 check(roles::changes(opposite.first,opposite.second),"new local strong phase can contradict the global fit");
 check(!roles::changes({.8,.8,.4,.8},{.4,.4,.8,.4}),"isolated quarter is not a transition");
 check(!roles::changes({.8,.8,.4,0},{.4,.4,.8,.8}),"missing quarter is not a transition");
 rejected=false;try{(void)role_profiles(broken);}catch(const std::invalid_argument&){rejected=true;}
 check(rejected,"nonfinite observed role evidence rejected");
 namespace preview=smart_tempo::rhythm_preview;
 // Density changes use measured bins only. A partial/gapped run cannot
 // connect two unrelated halves, and no competing octave means no veto.
 auto density=[&](std::initializer_list<unsigned> counts,bool rival=true){
  std::vector<SectionCandidate> profile{{slow.id,slow.bpm,{}}};
  Frame begin=0;
  for(unsigned n:counts){
   SectionPulse bin{};bin.span={begin,begin+rate*6};begin=bin.span.end;
   bin.observed=n;bin.matched=bin.weighted_matched=std::min(n,12u);
   profile[0].bins.push_back(bin);
  }
  if(rival)profile.push_back({fast.id,fast.bpm,{}});
  return preview::density_switch(profile,slow.id,slow.bpm,rate);
 };
 check(density({12,12,24,24})&&density({24,24,12,12}),"two sustained regimes veto the single pulse in either direction");
 check(density({4,6,12,12,24,24,3}),"sustained density change inside longer audio");
 check(!density({12,12,24})&&!density({12,12,24,12})&&!density({24,24,0,12,12}),"short fill or silent gap cannot prove transition");
 check(!density({12,12,24,24},false)&&!density({12,12,12,12}),"require octave rival and changed density");
 // The same slower pulse dominates around a long break, but two
 // matches in the interrupted bin cannot release a replacement.
 std::vector<WeightedEvent> around;
 auto interrupted_fast=fast,interrupted_slow=slow;
 interrupted_fast.matched.clear();interrupted_slow.matched.clear();
 for(std::size_t i=0;i<events.size();++i){
  auto t=events[i].frame;
  if(t>=7*rate&&t<12*rate)continue;
  around.push_back(events[i]);interrupted_fast.matched.push_back(t);
  if(i%2==0)interrupted_slow.matched.push_back(t);
 }
 std::vector<SectionCandidate> interrupted{
  {fast.id,fast.bpm,section_profile(interrupted_fast,around,span,rate)},
  {slow.id,slow.bpm,section_profile(interrupted_slow,around,span,rate)}};
 check(!section_preference(interrupted,fast.id,rate)&&preview::sparse_octave_conflict(interrupted,fast.id,rate),
       "persistent octave conflict around a break can only veto");
 check(!preview::sparse_octave_conflict(sparse,fast.id,rate)&&!preview::sparse_octave_conflict(choices,fast.id,rate),
       "sparse support alone or continuous audio does not establish a gap");
 auto other=interrupted;other[1].bins.back().matched_energy*=.25;
 check(!preview::sparse_octave_conflict(other,fast.id,rate),"contrary evidence after break blocks octave veto");
 other=interrupted;other[0].bins[1].weighted_matched--;
 check(!preview::sparse_octave_conflict(other,fast.id,rate),"need complete observed anchor clock");
 cancelled=false;
 try{(void)preview::sparse_octave_conflict(interrupted,fast.id,rate,[]{throw Cancelled{};});}catch(const Cancelled&){cancelled=true;}
 check(cancelled,"cancellable sparse section review");
 // Contextual quiet evidence uses three distinct measured attack windows,
 // never a weaker global noise threshold or a single neighboring peak.
 {
  const auto geo=feature_geometry(rate);
  FeatureRun quiet{{0,span.end},{}};
  std::vector<Event> onset;
  for(Frame t:{Frame(4.5*rate),Frame(5*rate),Frame(5.5*rate),Frame(6*rate),
               Frame(10*rate),Frame(10.5*rate),Frame(11*rate),Frame(11.5*rate)})
   onset.push_back({t,1.,{}});
  for(Frame t=geo.fft_size/2;t+geo.fft_size/2<=span.end;t+=geo.hop){
   double rms=.02;
   for(const auto& e:onset)if(std::max(t,e.frame)-std::min(t,e.frame)<=geo.hop)
    rms=(e.frame==6*rate||e.frame==10*rate)?.03:.30;
   quiet.frames.push_back({t,{},rms});
  }
  check(smart_tempo::rhythm_pause_trial::find_gaps(quiet,onset,rate).empty(),"weak bordering attacks retain strict pause behavior");
  const auto context=smart_tempo::rhythm_pause_trial::find_gaps(quiet,onset,rate,{},true);
  check(context.size()==1&&context.front().contextual&&context.front().peak==.02&&
        context.front().left==.30&&context.front().right==.30,"three distinct attacks on each side recover actual quiet interval");
  auto loud=quiet;
  for(auto& f:loud.frames)if(f.center>=8*rate&&f.center<9*rate)f.rms=.04;
  check(smart_tempo::rhythm_pause_trial::find_gaps(loud,onset,rate,{},true).empty(),"context cannot hide audible interior");
  auto single=quiet;
  for(auto& f:single.frames)if(f.center<6*rate&&
    std::max(f.center,Frame(4.5*rate))-std::min(f.center,Frame(4.5*rate))>geo.hop)f.rms=.02;
  check(smart_tempo::rhythm_pause_trial::find_gaps(single,onset,rate,{},true).empty(),"one loud attack cannot establish a phrase reference");
 }
 // Stationary floor is separate acoustic evidence, never a beat selection.
 for(unsigned sample_rate:{8000u,16000u,44100u,48000u,96000u,192000u}){
  using smart_tempo::rhythm_stationary_floor::observe;
  const auto hop=sample_rate/200;
  const std::size_t extent=24*sample_rate/hop;
  std::vector<double> signal(extent,.003);
  for(std::size_t i=0;i<extent;++i)if(i<8*sample_rate/hop||i>=12*sample_rate/hop){
   if(i%70<5)signal[i]=.3;
  }
  auto w=observe(signal,sample_rate,hop,[]{});
  check(w&&w->end-w->begin==(2*sample_rate+hop-1)/hop,"stationary floor duration and flanks");
  auto attenuated=signal;
  for(std::size_t i=8*sample_rate/hop;i<12*sample_rate/hop;++i)if(i%70<5)attenuated[i]=.009;
  check(!observe(attenuated,sample_rate,hop,[]{}),"quiet continuing attacks are not a stationary floor");
  std::vector<double> flat(extent,.003);
  check(!observe(flat,sample_rate,hop,[]{}),"flat track has no acoustic flanks");
  auto noisy=signal;
  for(std::size_t i=8*sample_rate/hop;i<12*sample_rate/hop;++i)noisy[i]+=.00003*(int(i%11)-5);
  check(bool(observe(noisy,sample_rate,hop,[]{})),"small stationary residual variation");
  auto bad=signal;bad[100]=std::numeric_limits<double>::quiet_NaN();bool fail=false;
  try{(void)observe(bad,sample_rate,hop,[]{});}catch(const std::invalid_argument&){fail=true;}
  check(fail,"nonfinite floor observation rejected");
  bool stopped=false;
  try{(void)observe(signal,sample_rate,hop,[]{throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
  check(stopped,"stationary floor scan remains cancellable");
 }
 // A missing event cannot be filled in or shared between observations.
 const Checkpoint band_checkpoint{};WorkPoll band_poll(band_checkpoint);
 std::vector<Event> band_events;
 for(auto t:fast.matched)band_events.push_back({t,1.,{}});
 check(preview::project_band(slow,band_events,400,band_poll)==slow.matched,"exact projection on observed clock");
 auto shifted=slow;
 for(auto& t:shifted.matched)t+=560;
 check(preview::project_band(shifted,band_events,720,band_poll)==slow.matched&&
       preview::project_band(shifted,band_events,400,band_poll).empty(),"band delay never loosens selected-source matching");
 auto ambiguous=band_events;ambiguous.insert(ambiguous.begin()+1,{band_events.front().frame+160,1.,{}});
 check(preview::project_band(slow,ambiguous,400,band_poll).empty(),"two raw events in window are ambiguous");
 auto reused=slow;reused.matched.insert(reused.matched.begin()+1,slow.matched.front()+160);
 check(preview::project_band(reused,band_events,400,band_poll).empty(),"cannot reuse the same raw onset");
 auto lost=slow;lost.matched.erase(lost.matched.begin()+8);
 check(preview::repeated_intervals(slow,span.end,rate,band_poll)&&
       !preview::repeated_intervals(lost,span.end,rate,band_poll),"short missing beat cannot count as long interruption");
 check(preview::repeated_intervals(gap,span.end,rate,band_poll),"integer gap keeps observed phase");
 auto displaced=gap;for(auto& t:displaced.matched)if(t>rate*12)t+=2000;
 check(!preview::repeated_intervals(displaced,span.end,rate,band_poll),"post-gap phase change blocks band veto");
 check(preview::repeated_intervals(displaced,span.end,rate,band_poll,true),
       "an independent regular rival remains evidence across a phase reset");
 check(!preview::repeated_intervals(lost,span.end,rate,band_poll,true),
       "phase reset option does not forgive a short missing beat");
 // A measured displaced bass motif must remain one complete repeated
 // clock; neither interpolation nor an off-grid event is allowed.
 std::vector<Event> motif_bass,motif_raw;
 Pulse motif_beat{};motif_beat.bpm=120.;
 for(unsigned i=0;i<48;++i){
  const Frame t=800+8000*i+(i%4==2?2000:0);
  motif_bass.push_back({t,1.,{}});motif_raw.push_back({t,1.,{}});
  if(t+4000<384000)motif_raw.push_back({t+4000,1.,{}});
  if(i%4!=2)motif_beat.matched.push_back(t);
 }
 auto motif_test=[&](const auto& low,const auto& raw,const auto& beat){
  return preview::displaced_beat_motif(low,raw,beat,384000,16000,band_poll);
 };
 check(motif_test(motif_bass,motif_raw,motif_beat),"repeated actual displaced bass clock");
 {
  auto low=motif_bass;low.insert(low.begin()+9,{motif_bass[8].frame+4000,1.,{}});
  auto proof=[&](const auto& b,const auto& r,const auto& q){
   return preview::recovered_displaced_motif(b,r,q,384000,16000,band_poll);
  };
  check(proof(low,motif_raw,motif_beat),"observed extra bass halfbeat preserves recurring motif");
  auto missing=low;missing.erase(missing.begin()+10);
  check(!proof(missing,motif_raw,motif_beat),"missing primary cannot be recovered");
  auto missing_raw=motif_raw;missing_raw.erase(missing_raw.begin()+17);
  check(!proof(low,missing_raw,motif_beat),"extra bass attack requires raw counterpart");
  auto unmatched=motif_beat;unmatched.matched.erase(unmatched.matched.begin());
  check(!proof(low,motif_raw,unmatched),"all measured primary source identities required");
  auto shifted=motif_raw;auto selected=motif_beat;
  for(auto& e:shifted)e.frame+=80;
  for(auto& t:selected.matched)t+=80;
  check(proof(motif_bass,shifted,selected),"phase correction uses actual selected source in both halves");
  auto duplicate=motif_raw;duplicate.insert(duplicate.begin()+1,{880,1.,{}});
  check(!proof(low,duplicate,motif_beat),"duplicate raw slot veto");
 }
 auto motif_missing=motif_bass;motif_missing.erase(motif_missing.begin()+8);
 check(!motif_test(motif_missing,motif_raw,motif_beat),"missing bass onset cannot be synthesized");
 auto motif_foreign=motif_raw;motif_foreign.insert(motif_foreign.begin()+1,{1700,1.,{}});
 check(!motif_test(motif_bass,motif_foreign,motif_beat),"independent off-grid onset blocks selection");
 auto motif_unbound=motif_beat;motif_unbound.matched.erase(motif_unbound.matched.begin());
 check(!motif_test(motif_bass,motif_raw,motif_unbound),"normal beat must retain measured source");
 {
  std::vector<Event> raw;std::vector<Frame> alias;
  for(Frame t=800;t<384000;t+=2000){
   const auto i=(t-800)/2000;Event e{t,1.,{}};e.flux[i%4]=1.;raw.push_back(e);
   if(i%6==0)alias.push_back(t);
  }
  auto proof=[&](const auto& events,const auto& rival,double other=80.){
   return preview::quarter_grid_alias(events,rival,800,120.,other,384000,16000,band_poll);
  };
  check(proof(raw,alias),"quarter grid integer decimation retains spectral roles");
  check(!proof(raw,alias,90.),"noninteger rival remains independent");
  auto shifted=alias;shifted[1]+=2000;
  check(!proof(raw,shifted),"rival cannot change its residue");
  auto half=alias;half.resize(half.size()/2);
  check(!proof(raw,half),"both halves must support the same roles");
  auto distinct=raw;
  for(auto& e:distinct)if(std::binary_search(alias.begin(),alias.end(),e.frame)){e.flux={};e.flux[5]=1.;}
  check(!proof(distinct,alias),"distinct spectrum preserves veto");
  auto duplicate=raw;duplicate.insert(duplicate.begin()+1,{880,1.,raw.front().flux});
  check(!proof(duplicate,alias),"duplicate quarter slot is not independent evidence");
 }
 {
  // A repeated displaced pair may perturb the measured rival intervals.
  // Its nominal role, not the physical event timestamp, explains the alias.
  std::vector<Event> bass,raw;std::vector<Frame> rival;
  for(unsigned i=0;i<48;++i){
   const Frame t=800+8000*i+(i%4==2?2000:0);
   Event low{t,1.,{}};low.flux[0]=1.;bass.push_back(low);raw.push_back(low);
   Event half{t+4000,1.,{}};half.flux[2]=1.;raw.push_back(half);
   if((4*i)%10==0)rival.push_back(t);
   if((4*i+2)%10==0)rival.push_back(t+4000);
  }
  std::sort(rival.begin(),rival.end());
  auto proof=[&](const auto& b,const auto& r,const auto& v,double other=48.){
   return preview::displaced_pair_alias(b,r,v,120.,other,384000,16000,band_poll);
  };
  check(proof(bass,raw,rival),"displaced pair preserves role and spectral decimation");
  check(!preview::quarter_grid_alias(raw,rival,800,120.,48.,384000,16000,band_poll),
        "physical rival phase is genuinely shifted");
  check(!proof(bass,raw,rival,90.),"noninteger decimation is not an alias");
  auto missing=raw;missing.erase(missing.begin()+5);
  check(!proof(bass,missing,rival),"displaced pair requires every observed partner");
  auto shifted=rival;shifted[1]=raw[3].frame;std::sort(shifted.begin(),shifted.end());
  check(!proof(bass,raw,shifted),"inconsistent nominal residue");
  auto distinct=raw;
  for(auto& e:distinct)if(std::binary_search(rival.begin(),rival.end(),e.frame)){e.flux={};e.flux[5]=1.;}
  check(!proof(bass,distinct,rival),"separate rival timbre remains a veto");
  auto moved=raw;
  for(auto& e:moved)if((e.frame-800)%32000==22000&&std::binary_search(rival.begin(),rival.end(),e.frame)){
   e.flux={};e.flux[5]=1.;
  }
  check(!proof(bass,moved,rival),"moved role cannot conceal separate timbre");
  auto first=rival;first.resize(first.size()/2);
  check(!proof(bass,raw,first),"both halves must contain displaced rival evidence");
 }
 {
  unsigned checked=0;
  for(unsigned sr:{8000u,16000u,44100u,48000u,96000u,192000u})
   for(double bpm:{80.,102.,120.,132.,156.,180.}){
    const double period=60.*sr/bpm,origin=sr*.05;
    const auto extent=Frame(std::llround(origin+48*period));
    std::vector<Event> bass,raw;std::vector<Frame> rival;
    for(unsigned i=0;i<48;++i){
     const double t=origin+(i+(i%4==2?.25:0.))*period;
     Event a{Frame(std::llround(t)),1.,{}},b{Frame(std::llround(t+.5*period)),1.,{}};
     a.flux[0]=1.;b.flux[2]=1.;bass.push_back(a);raw.push_back(a);raw.push_back(b);
     if((4*i)%10==0)rival.push_back(a.frame);
     if((4*i+2)%10==0)rival.push_back(b.frame);
    }
    auto proof=[&](const auto& r,const auto& v){
     return preview::displaced_pair_alias(bass,r,v,bpm,.4*bpm,extent,sr,band_poll);
    };
    if(!proof(raw,rival))throw std::runtime_error("multi-rate displaced pair positive");
    auto missing=raw;missing.erase(missing.begin()+5);
    if(proof(missing,rival))throw std::runtime_error("multi-rate missing partner");
    auto distinct=raw;for(auto& e:distinct)if(std::binary_search(rival.begin(),rival.end(),e.frame)){
     e.flux={};e.flux[5]=1.;
    }
    if(proof(distinct,rival))throw std::runtime_error("multi-rate independent timbre");
    checked+=3;
   }
  check(checked==108,"108 multi-rate displaced-pair positive and adversarial controls");
 }
 {
  // The onset detector is thresholded; a complete feature capture must
  // still reject unexplained physical energy outside observed attack roles.
  const unsigned sr=16000;const Frame extent=384000;
  const auto geo=feature_geometry(sr);
  std::vector<Event> bass,raw;
  for(Frame t=800;t<extent;t+=8000){
   Event e{t,1.,{}};e.flux[0]=1.;bass.push_back(e);raw.push_back(e);
   if(t+4000<extent){e.frame=t+4000;e.flux={};e.flux[2]=1.;raw.push_back(e);}
  }
  FeatureRun capture{{0,extent},{}};
  for(Frame t=geo.fft_size/2;t+geo.fft_size/2<=extent;t+=geo.hop){
   Feature f{};f.center=t;f.rms=.001;
   for(const auto& e:raw)if(t>=e.frame&&t-e.frame<=320){f.rms=.16;break;}
   capture.frames.push_back(f);
  }
  auto proof=[&](const auto& c){return preview::pair_residual_quiet(c,bass,raw,extent,sr,band_poll);};
  check(proof(capture),"quiet residual corroborates the complete pair");
  auto extra=capture;for(auto& f:extra.frames)if(f.center>=2400&&f.center<=2640)f.rms=.05;
  check(!proof(extra),"unassigned energy rejects a missed second clock");
  auto late=capture;for(auto& f:late.frames)if(f.center>=202400&&f.center<=202640)f.rms=.05;
  check(!proof(late),"quiet residual required independently in each half");
  auto truncated=capture;truncated.frames.pop_back();
  check(!proof(truncated),"quiet proof requires complete feature inventory");
  auto wrong=capture;wrong.frames[20].center++;
  check(!proof(wrong),"quiet proof binds the actual feature clock");
 }
 // Exercise observed-frame proof at native sample clocks and realistic
 // track lengths. This is a helper regression, not a decoded audio claim.
 {
  constexpr unsigned rates[]{8000,16000,44100,48000,96000,192000};
  constexpr double tempos[]{48,72,102,120,156,180,240};
  unsigned motif_count=0,alias_count=0;
  auto frame=[](double t){return Frame(std::llround(t));};
  auto sorted=[](std::vector<Event>& v){
   std::sort(v.begin(),v.end(),[](const Event& a,const Event& b){return a.frame<b.frame;});
  };
  auto require=[](bool pass,const char* tag,unsigned sr,double bpm,unsigned beats){
   if(!pass)throw std::runtime_error(std::string(tag)+" rate="+std::to_string(sr)+
                                   " bpm="+std::to_string(bpm)+" beats="+std::to_string(beats));
  };
  for(unsigned sr:rates)for(double bpm:tempos){
   const auto hop=sr/200;const double period=60.*sr/bpm,quarter=period/4;
   const Frame origin=frame(.10*sr);
   for(unsigned repeat:{4u,5u,7u})for(unsigned target:{48u,240u}){
    const auto beats=target-target%repeat;
    const auto extent=frame(beats*period);
    std::vector<Event> bass,raw;std::vector<Frame> selected,extras;
    for(unsigned i=0;i<beats;++i){
     const auto t=frame(origin+i*period+(i%repeat==2?quarter:0.));
     bass.push_back({t,1.,{}});raw.push_back({t,1.,{}});
     const auto extra=frame(t+period/2);
     if(extra<extent)raw.push_back({extra,1.,{}});
     if(i%repeat!=2)selected.push_back(t);
     if((i==2*repeat||i==beats/2+repeat)&&i%repeat!=2)extras.push_back(extra);
    }
    auto low=bass;for(auto t:extras)low.push_back({t,1.,{}});sorted(low);sorted(raw);
    for(int delay:{-int(hop/2),0,int(hop/2)}){
     auto hits=raw;Pulse q{};q.bpm=bpm;q.matched=selected;
     auto move=[&](Frame t){return Frame(static_cast<long long>(t)+delay);};
     for(auto& e:hits)e.frame=move(e.frame);
     for(auto& t:q.matched)t=move(t);
     auto proof=[&](const auto& b,const auto& r,const auto& p){
      return preview::recovered_displaced_motif(b,r,p,extent,sr,band_poll);
     };
     auto verify=[&](bool pass,const char* tag){require(pass,tag,sr,bpm,beats);++motif_count;};
     verify(proof(low,hits,q),"valid displaced frame motif");
     auto missing=low;missing.erase(missing.begin()+1);
     verify(!proof(missing,hits,q),"missing primary");
     auto unbound=q;unbound.matched.erase(unbound.matched.begin());
     verify(!proof(low,hits,unbound),"missing selected source");
     auto duplicate=hits;duplicate.push_back({hits.front().frame+std::max(1u,hop/4),1.,{}});sorted(duplicate);
     verify(!proof(low,duplicate,q),"duplicate grid slot");
     auto off=hits;off.push_back({hits.front().frame+frame(quarter/2),1.,{}});sorted(off);
     verify(!proof(low,off,q),"off grid");
     auto absent=hits;absent.erase(std::remove_if(absent.begin(),absent.end(),
          [&](const Event& e){return e.frame==move(extras.front());}),absent.end());
     verify(!proof(low,absent,q),"missing extra raw halfbeat");
    }
   }
   for(unsigned beats:{42u,45u,48u,238u,240u})for(unsigned stride:{6u,10u}){
    const double other=4*bpm/stride;if(other<30)continue;
    const Frame extent=frame(beats*period);std::vector<Event> raw;std::vector<Frame> rival;
    for(unsigned i=0;i<4*beats;++i){
     const auto t=frame(origin+i*quarter);if(t>=extent)break;
     Event e{t,1.,{}};e.flux[i%4]=1.;raw.push_back(e);
     if(i%stride==0)rival.push_back(t);
    }
    auto proof=[&](const auto& r,const auto& v,double candidate){
     return preview::quarter_grid_alias(r,v,origin,bpm,candidate,extent,sr,band_poll);
    };
    auto verify=[&](bool pass,const char* tag){require(pass,tag,sr,bpm,beats);++alias_count;};
    verify(proof(raw,rival,other),"valid quarter alias");
    auto shifted=rival;shifted[0]=raw[1].frame;
    verify(!proof(raw,shifted,other),"changed residue");
    auto distinct=raw;for(auto& e:distinct)if(std::binary_search(rival.begin(),rival.end(),e.frame)){e.flux={};e.flux[5]=1.;}
    verify(!proof(distinct,rival,other),"distinct spectral role");
    auto half=rival;half.erase(std::lower_bound(half.begin(),half.end(),extent/2),half.end());
    verify(!proof(raw,half,other),"one sided alias");
    verify(!proof(raw,rival,4*bpm/(stride+.3)),"noninteger alias");
   }
  }
  check(motif_count==4536&&alias_count==1800,"6336 multi-rate observed-frame and spectral controls");
 }
 // Two regions with real alternating attacks. The gap itself is never
 // counted as support for either the pulse or the subdivision.
 std::vector<Event> phrase_events;
 for(auto t:interrupted_fast.matched)phrase_events.push_back({t,1.,{}});
 const std::vector<Span> regions{{0,rate*7},{rate*12,span.end}};
 const auto confirmed=[&](const auto& raw,const auto& beat,const auto& sub,bool reset=false){
  return preview::subdivided_sections(raw,beat,sub,regions,rate,band_poll,reset);
 };
 check(confirmed(phrase_events,interrupted_slow,interrupted_fast),"corroborated phrases preserve a measured beat");
 // A complete actual raw half-grid may contain real subdivisions which
 // were not matched by a faster histogram candidate. No raw onset is added.
 {
  auto half=interrupted_fast;
  half.matched.erase(half.matched.begin()+4,half.matched.begin()+6);
  check(preview::observed_halfgrid(phrase_events,interrupted_slow,half,regions,rate,band_poll),
        "observed half-grid corroborates existing incomplete faster candidate");
  auto lost_raw=phrase_events;lost_raw.erase(lost_raw.begin()+4);
  check(!preview::observed_halfgrid(lost_raw,interrupted_slow,half,regions,rate,band_poll),
        "missing actual raw slot cannot be synthesized");
  auto spectral=phrase_events;std::vector<Frame> alias;
  for(std::size_t i=0;i<spectral.size();++i){
   const auto t=spectral[i].frame;
   spectral[i].flux[std::binary_search(interrupted_slow.matched.begin(),interrupted_slow.matched.end(),t)?0:5]=1.;
   if(i%3==0)alias.push_back(t);
  }
  check(preview::decimated_slots(spectral,alias,regions,120.,80.,band_poll),
        "regular decimation has one observed residue per phrase");
  auto shifted_alias=alias;shifted_alias[2]+=4000;
  check(!preview::decimated_slots(spectral,shifted_alias,regions,120.,80.,band_poll),
        "an interior phase switch cannot masquerade as decimation");
  check(!preview::decimated_slots(spectral,alias,regions,120.,90.,band_poll),
        "noninteger stride remains a competing clock");
  check(preview::same_role_spectra(spectral,interrupted_slow.matched,alias,span.end,band_poll),
        "decimated slots retain the same measured spectral role");
  for(auto& e:spectral)if(std::binary_search(alias.begin(),alias.end(),e.frame)){e.flux={};e.flux[2]=1.;}
  check(!preview::same_role_spectra(spectral,interrupted_slow.matched,alias,span.end,band_poll),
        "a genuinely distinct shared-grid spectral role still vetoes");
 }
 // Strict-gap secondary proof: incomplete histogram coverage is allowed
 // only when the actual half-grid is complete and the finer slots are real.
 {
  auto extra=phrase_events;
  extra.insert(extra.begin()+5,{phrase_events[4].frame+2000,1.,{}});
  auto half=interrupted_fast;half.matched.erase(half.matched.begin()+4);
  std::vector<Event> core;
  auto verify=[&](const auto& raw,const auto& beat,const auto& sub){
   core.clear();return preview::observed_subdivided_halfgrid(raw,beat,sub,regions,rate,band_poll,core);
  };
  check(verify(extra,interrupted_slow,half)&&core.size()==phrase_events.size(),"strict gap retains observed half-grid despite finer attack");
  check(std::equal(core.begin(),core.end(),phrase_events.begin(),[](const auto& a,const auto& b){return a.frame==b.frame;}),"strict gap core preserves exact measured frames");
  // Actual PCM feature capture, rather than fabricated onset strengths.
  std::vector<float> pcm(span.end,0.f);
  auto paint=[&](Frame t,float amplitude){
   for(Frame j=0;j<160&&t+j<span.end;++j)pcm[t+j]=(j%2?amplitude:-amplitude);
  };
  for(const auto& e:extra)paint(e.frame,
   std::binary_search(interrupted_slow.matched.begin(),interrupted_slow.matched.end(),e.frame)?.3f:.075f);
  auto capture=[&](){Extractor ex(rate,1);ex.push(0,pcm.data(),pcm.size());return ex.finish();};
  auto measured=capture();
  auto energy=[&](const auto& f){return preview::uniform_subdivision_energy(f,core,interrupted_slow,regions,rate,span.end,band_poll);};
  check(energy(measured.runs.at(0)),"actual PCM carries uniform observed subdivision energy");
  paint(phrase_events[1].frame,.2f);
  check(!energy(capture().runs.at(0)),"second layer on a measured slot rejects subdivision energy proof");
  measured.runs.at(0).frames.pop_back();
  check(!energy(measured.runs.at(0)),"incomplete capture rejects subdivision energy proof");
  check(!verify(phrase_events,interrupted_slow,half),"strict secondary proof needs a finer attack or bounded jitter");
  auto bad=extra;bad.erase(bad.begin()+6);
  check(!verify(bad,interrupted_slow,half),"strict gap cannot bridge a missing base slot");
  bad=extra;bad[5].frame+=400;
  check(!verify(bad,interrupted_slow,half),"off-grid finer attack cannot be discarded");
  bad=extra;bad.insert(bad.begin()+6,{bad[5].frame+80,1.,{}});
  check(!verify(bad,interrupted_slow,half),"duplicate finer attack cannot be discarded");
  bad=extra;bad.insert(bad.begin(),{400,1.,{}});
  check(!verify(bad,interrupted_slow,half),"foreign pre-grid event remains a veto");
  bad=extra;bad.insert(std::lower_bound(bad.begin(),bad.end(),rate*9,[](const auto& e,Frame f){return e.frame<f;}),{rate*9,1.,{}});
  check(!verify(bad,interrupted_slow,half),"extra attack in verified silence is not consumed");
  auto bad_fast=half;bad_fast.matched.insert(std::lower_bound(bad_fast.matched.begin(),bad_fast.matched.end(),extra[5].frame),extra[5].frame);
  check(!verify(extra,interrupted_slow,bad_fast),"a fast source touching a finer slot cannot be passed off as a half-clock");
  bad_fast=half;bad_fast.matched.erase(bad_fast.matched.begin()+1,bad_fast.matched.begin()+10);
  check(!verify(extra,interrupted_slow,bad_fast),"insufficient observed fast-source coverage vetoes");
  auto drift=phrase_events;auto drift_beat=interrupted_slow,drift_fast=interrupted_fast;
  auto perturb=[&](std::size_t a,long delta){
   const auto before=drift[a].frame;const auto after=Frame(long(before)+delta);drift[a].frame=after;
   for(auto* seq:{&drift_beat.matched,&drift_fast.matched})for(auto& t:*seq)if(t==before)t=after;
  };
  perturb(3,-100);perturb(4,100);
  check(verify(drift,drift_beat,drift_fast),"one quantized interval may deviate while both phases remain measured");
  perturb(7,-100);perturb(8,100);
  check(!verify(drift,drift_beat,drift_fast),"repeated excess timing deviation vetoes within one phrase");
 }
 auto reset_slow=interrupted_slow,reset_fast=interrupted_fast;
 auto reset_events=phrase_events;
 for(auto& t:reset_slow.matched)if(t>=12*rate)t+=1000;
 for(auto& t:reset_fast.matched)if(t>=12*rate)t+=1000;
 for(auto& e:reset_events)if(e.frame>=12*rate)e.frame+=1000;
 check(!confirmed(reset_events,reset_slow,reset_fast),"continuous-phase proof remains unchanged");
 check(confirmed(reset_events,reset_slow,reset_fast,true),"same observed tempo after silence with a fresh phase");
 auto reset_bad=reset_slow;reset_bad.matched.back()+=400;
 check(!confirmed(reset_events,reset_bad,reset_fast,true),"phase reset never authorizes an unmatched beat");
 auto offgrid=reset_events;
 offgrid.insert(offgrid.begin()+28,{rate*9,1.,{}});
 check(!confirmed(offgrid,reset_slow,reset_fast,true),"phase reset never hides an attack inside the measured gap");
 auto fewer=interrupted_fast;fewer.matched.erase(fewer.matched.begin()+3);
 auto incomplete=phrase_events;incomplete.erase(incomplete.begin()+3);
 check(!confirmed(incomplete,interrupted_slow,fewer),"one unobserved midpoint blocks pause recovery");
 auto shifted_phrase=interrupted_slow;shifted_phrase.matched.pop_back();
 check(!confirmed(phrase_events,shifted_phrase,interrupted_fast),"cannot omit final beat witness");
 auto extra=phrase_events;extra.insert(extra.begin()+1,{2800,1.,{}});
 check(confirmed(extra,interrupted_slow,interrupted_fast),"a finer subdivision can also be measured");
 extra[1].frame+=400;
 check(!confirmed(extra,interrupted_slow,interrupted_fast),"unrelated intervening attack blocks recovery");
 extra=phrase_events;extra.insert(extra.begin()+28,{rate*9,1.,{}});
 check(!confirmed(extra,interrupted_slow,interrupted_fast),"a gap cannot hide a raw attack");
 auto drift_test=[&](const Pulse& p){
  return preview::opposing_drift(p.bpm,rate,p.matched.size(),[&](std::size_t i){return p.matched[i];},band_poll);
 };
 auto drifting=interrupted_slow;
 for(std::size_t i=0;i<drifting.matched.size();++i)
  drifting.matched[i]=i<14?800+i*7970:rate*12+800+(i-14)*8030;
 check(drift_test(drifting),"small opposite timing errors accumulate across phrases");
 check(!drift_test(displaced),"phase reset without drift stays eligible");
 drifting.matched[5]+=500;
 check(!drift_test(drifting),"a displaced attack cannot prove sustained drift");
 std::vector<Frame> three,two;
 for(Frame i=0;i<96;++i){
  if(i%2==0)three.push_back(i);
  if(i%3==0)two.push_back(i);
 }
 check(preview::interlocking(three,two,96,64,band_poll),"two interlocking bands cover their clock");
 check(!preview::interlocking(three,two,96,65,band_poll)&&
       !preview::interlocking(three,three,96,48,band_poll)&&
       !preview::interlocking(three,two,192,64,band_poll),"uncovered, identical or one-sided bands do not veto");
 cancelled=false;
 try{(void)preview::band_conflict({},fast,false,[]{throw Cancelled{};});}catch(const Cancelled&){cancelled=true;}
 check(cancelled,"band comparison honours cancellation before reading capture");
 namespace terminal=smart_tempo::rhythm_grid_terminal_trial;
 check(!terminal::section_veto(choices,slow.id,rate),"terminal grid keeps corroborated slower source");
 check(terminal::section_veto(choices,fast.id,rate),"terminal grid vetoes stronger octave rival");
 check(!terminal::section_veto(even,fast.id,rate),"terminal grid keeps corroborated faster source");
 check(terminal::section_veto(changing,slow.id,rate),"terminal grid vetoes measured role transition");
 check(terminal::section_veto(changing,fast.id,rate),"terminal grid role veto symmetric");
 cancelled=false;try{(void)terminal::section_veto(choices,fast.id,rate,[]{throw Cancelled{};});}catch(const Cancelled&){cancelled=true;}
 check(cancelled,"terminal grid cancellation does not release a source");
 std::cout<<"TOTAL "<<n<<" PASS\n";
}
