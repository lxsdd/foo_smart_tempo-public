#pragma once
#include "rhythm_pulse_research.hpp"
#include <ostream>
#include <iomanip>
#include <locale>
namespace smart_tempo::rhythm_pulse_research {
// Only fixed ASCII tokens, finite numeric values and exact source IDs are
// emitted. One canonical row implementation for the stdin analyzer and
// bounded native JSON output. No repeated acoustic analysis or row buffer.
inline void write_research_rows(std::ostream& o,const ShadowResult& r,const ResearchEvidence& e,
 bool json=false,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!r.complete||r.views.size()!=8||!r.rate)throw std::invalid_argument("research receipt capture");
 o.imbue(std::locale::classic());o<<std::setprecision(17);
 bool first=true;
 if(json)o<<'[';
 auto row=[&](auto emit){poll.tick();if(json){if(!first)o<<',';o<<'"';}emit();if(json)o<<'"';else o<<'\n';first=false;};
 auto source=[&](unsigned view,Identity id,double bpm){
  const auto& board=r.views.at(view).global.pulses;
  const auto it=std::find_if(board.begin(),board.end(),[&](const Pulse& p){poll.tick();return p.id==id;});
  if(it==board.end()||it->bpm!=bpm||!std::isfinite(bpm))throw std::invalid_argument("research receipt source");
  o<<view<<' '<<id.analysis<<' '<<id.serial<<' '<<bpm;
 };
 auto assessment=[&](const char* pulse_tag,const char* layer_tag,const Assessment& a){
  if((a.preference&&a.unresolved_layers)||(a.layers&&!a.unresolved_layers)||(a.preference&&a.layers))
   throw std::invalid_argument("research scalar/layer conflict");
  row([&]{o<<pulse_tag<<' ';if(a.preference)source(4,a.preference->source,a.preference->bpm);else o<<"NONE";});
  row([&]{o<<layer_tag<<' ';if(a.layers){source(4,a.layers->a,a.layers->bpm_a);o<<' ';source(4,a.layers->b,a.layers->bpm_b);}
    else o<<(a.unresolved_layers?"UNRESOLVED":"NONE");});
 };
 const auto& d=r.decision;
 if((d.source&&(e.pulse.preference||e.pulse.layers||e.pulse.unresolved_layers||e.strict.preference||e.strict.layers||e.strict.unresolved_layers))||
    e.strict.unresolved_layers!=e.pulse.unresolved_layers||
    (e.strict.preference&&(!e.pulse.preference||!(e.strict.preference->source==e.pulse.preference->source)||e.strict.preference->bpm!=e.pulse.preference->bpm))||
    (e.strict.layers&&(!e.pulse.layers||!(e.strict.layers->a==e.pulse.layers->a)||!(e.strict.layers->b==e.pulse.layers->b)||
                        e.strict.layers->bpm_a!=e.pulse.layers->bpm_a||e.strict.layers->bpm_b!=e.pulse.layers->bpm_b)))
  throw std::invalid_argument("research strict projection");
 assessment("PULSE","LAYERS",e.pulse);
 assessment("STRICT_PULSE","STRICT_LAYERS",e.strict);
 unsigned view=0;std::optional<Identity> anchor,active;
 const std::vector<SectionCandidate>* profile=nullptr;
 if(d.source){
  if(!e.research_sections.empty()||e.sections.empty())throw std::invalid_argument("terminal research profile");
  view=d.view;anchor=d.source;active=e.section_choice?e.section_choice:d.source;profile=&e.sections;
 }else{
  if(!e.sections.empty()||e.section_choice)throw std::invalid_argument("held terminal research profile");
  if(e.strict.preference){view=4;anchor=e.strict.preference->source;}
  else if(r.tactus&&r.tactus->preference){view=r.tactus->preference->view;anchor=r.tactus->preference->source;}
  if(anchor){if(e.research_view!=view||e.research_sections.empty())throw std::invalid_argument("research profile missing");active=anchor;profile=&e.research_sections;}
  else if(!e.research_sections.empty())throw std::invalid_argument("research profile without scalar");
 }
 if(profile){
  const auto& board=r.views.at(view).global.pulses;
  if(profile->size()!=board.size()||e.transition_view!=view)throw std::invalid_argument("research board extent");
  const auto span=r.views.at(view).global.observations.at(0).decoded;
  for(std::size_t i=0;i<profile->size();++i){
   poll.tick();const auto& c=profile->at(i);const auto& p=board[i];
   if(!(c.source==p.id)||c.bpm!=p.bpm)throw std::invalid_argument("research board order/source");
   if(c.bins.size()!=profile->front().bins.size())throw std::invalid_argument("research shared section count");
   Frame start=span.begin;std::size_t bin_index=0;
   for(const auto& b:c.bins){
    poll.tick();
    if(start>=span.end||b.span.begin!=start||b.span.end!=temporal_bin_end(start,span.end,r.rate)||
       !std::isfinite(b.total)||!std::isfinite(b.matched_energy)||!std::isfinite(b.peak)||
       b.total<0||b.matched_energy<0||b.matched_energy>b.total||b.peak<0||b.peak>b.total||
       b.weighted_matched>std::min(b.matched,b.observed))throw std::invalid_argument("research section geometry");
    const auto& shared=profile->front().bins.at(bin_index++);
    if(b.observed!=shared.observed||b.total!=shared.total||b.peak!=shared.peak||
       (b.observed==0)!=(b.total==0)||(b.observed==0)!=(b.peak==0)||
       (b.weighted_matched==0)!=(b.matched_energy==0))
     throw std::invalid_argument("research shared section evidence");
    auto lo=std::lower_bound(p.matched.begin(),p.matched.end(),start),hi=std::lower_bound(lo,p.matched.end(),b.span.end);
    if(b.matched!=std::size_t(hi-lo)||b.first!=(lo==hi?0:*lo)||b.last!=(lo==hi?0:*(hi-1)))
     throw std::invalid_argument("research original matched frames");
    start=b.span.end;
   }
   if(start!=span.end)throw std::invalid_argument("research section coverage");
  }
  if(d.source&&!(section_preference(*profile,*anchor,r.rate,checkpoint)==e.section_choice))
   throw std::invalid_argument("research section recommendation");
  const auto expected=section_transition(*profile,*anchor,*active,r.rate,checkpoint);
  if(bool(expected)!=bool(e.transition)||(expected&&(!(expected->early==e.transition->early)||
     !(expected->late==e.transition->late)||expected->boundary!=e.transition->boundary)))
   throw std::invalid_argument("research chronological recommendation");
 }else if(e.transition)throw std::invalid_argument("research transition without scalar");
 row([&]{
  o<<"SECTION_PREFERENCE ";
  if(e.section_choice){
   const auto it=std::find_if(e.sections.begin(),e.sections.end(),[&](const SectionCandidate& c){poll.tick();return c.source==*e.section_choice;});
   if(it==e.sections.end())throw std::invalid_argument("research section source");
   source(d.view,it->source,it->bpm);
  }else o<<"NONE";
 });
 auto sections=[&](const char* tag,unsigned v,const std::vector<SectionCandidate>& list){
  for(const auto& c:list)for(const auto& b:c.bins)row([&]{
   o<<tag<<' '<<v<<' '<<c.source.analysis<<' '<<c.source.serial<<' '
    <<b.span.begin<<' '<<b.span.end<<' '<<b.observed<<' '<<b.matched<<' '<<b.weighted_matched<<' '
    <<b.total<<' '<<b.matched_energy<<' '<<b.peak<<' '<<b.first<<' '<<b.last;
  });
 };
 sections("SECTION",d.view,e.sections);sections("RESEARCH_SECTION",e.research_view,e.research_sections);
 row([&]{o<<"TRANSITION ";if(e.transition)o<<e.transition_view<<' '<<e.transition->early.analysis<<' '<<e.transition->early.serial<<' '
    <<e.transition->late.analysis<<' '<<e.transition->late.serial<<' '<<e.transition->boundary;else o<<"NONE";});
 if(json)o<<']';
 poll.check();
}
}
