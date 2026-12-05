#pragma once
#include "rhythm_hierarchy.hpp"
#include <set>
namespace smart_tempo::rhythm_r5e {
using namespace rhythm_r5d;
// Research path only. No replacement of scalar fusion or write eligibility.
enum class Edge { gap, no_overlap, tempo_change, insufficient, coherent, conflict };
inline const char* edge_name(Edge e){switch(e){case Edge::gap:return "gap";case Edge::no_overlap:return "no_overlap";case Edge::tempo_change:return "tempo_change";case Edge::insufficient:return "insufficient";case Edge::coherent:return "coherent";default:return "conflict";}}
struct Link {Edge kind;std::size_t a=0,b=0,shared=0;Frame tolerance=0;};
inline Link link(const SliceChoice& a,const SliceChoice& b,unsigned rate){
 if(!rate)throw std::invalid_argument("clock");
 if(!a.source||!b.source)return {Edge::gap};
 Span s{std::max(a.support.begin,b.support.begin),std::min(a.support.end,b.support.end)};
 if(s.begin>=s.end)return {Edge::no_overlap};
 if(!near(a.bpm,b.bpm,.04))return {Edge::tempo_change};
 auto i=std::lower_bound(a.matched.begin(),a.matched.end(),s.begin),ie=std::lower_bound(i,a.matched.end(),s.end);
 auto j=std::lower_bound(b.matched.begin(),b.matched.end(),s.begin),je=std::lower_bound(j,b.matched.end(),s.end);
 Link l{Edge::insufficient,std::size_t(ie-i),std::size_t(je-j),0,Frame(std::min(.025*rate,.10*60.*rate/std::max(a.bpm,b.bpm)))};
 while(i!=ie&&j!=je){auto x=*i,y=*j;if((x>y?x-y:y-x)<=l.tolerance){++l.shared;++i;++j;}else if(x<y)++i;else ++j;}
 if(std::min(l.a,l.b)>=2)l.kind=l.shared>=.7*std::max(l.a,l.b)?Edge::coherent:Edge::conflict;
 return l;
}
struct Path {std::vector<std::vector<SliceChoice>> board;std::vector<std::size_t> selected;std::vector<Link> links;std::vector<BeatSegment> segments;double score=0,coverage=0;};
inline double emission(const SliceChoice& c,unsigned rate){return c.source?double(c.owned.end-c.owned.begin)/(3.*rate)*(c.evidence.score-.58):0.;}
inline double cost(const SliceChoice& a,const SliceChoice& b){if(!a.source&&!b.source)return 0;if(!a.source||!b.source)return .04;return .10*std::min(2.,std::abs(std::log(a.bpm/b.bpm)))+(near(a.bpm,b.bpm,.15)?0:.08);}
// All admitted nodes remain in the board; conflict is a disallowed edge, not a
// fabricated veto on the source itself. Other unproven edges split beat segments.
inline Path solve(std::vector<std::vector<SliceChoice>> board,unsigned rate,Span extent){
 if(!rate||extent.begin>=extent.end)throw std::invalid_argument("path clock");
 Path p;p.board=std::move(board);if(p.board.empty())return p;
 std::vector<std::vector<double>> dp;std::vector<std::vector<std::size_t>> back;
 std::set<std::pair<std::uint64_t,std::uint64_t>> ids;
 for(std::size_t j=0;j<p.board.size();++j){auto& row=p.board[j];if(row.empty()||row[0].source||row.size()>512)throw std::invalid_argument("path row");auto s=row[0].support,o=row[0].owned;
 if(s.begin<extent.begin||s.end>extent.end||s.begin>=s.end||o.begin<s.begin||o.end>s.end||o.begin>=o.end||(j&&o.begin<p.board[j-1][0].owned.end))throw std::invalid_argument("path ownership");
 for(std::size_t k=0;k<row.size();++k){auto& c=row[k];if(c.support.begin!=s.begin||c.support.end!=s.end||c.owned.begin!=o.begin||c.owned.end!=o.end)throw std::invalid_argument("row span");if(!k){if(c.bpm||!c.matched.empty())throw std::invalid_argument("gap contents");continue;}
 if(!c.source||!c.source->analysis||!c.source->serial||!ids.emplace(c.source->analysis,c.source->serial).second||!std::isfinite(c.bpm)||c.bpm<30||c.bpm>360||!std::isfinite(c.evidence.score)||c.evidence.score<.58||c.evidence.score>1.00000000001||c.matched.size()<3||!std::is_sorted(c.matched.begin(),c.matched.end())||std::adjacent_find(c.matched.begin(),c.matched.end())!=c.matched.end()||c.matched.front()<s.begin||c.matched.back()>=s.end)throw std::invalid_argument("invalid node");}
 dp.emplace_back(row.size(),-std::numeric_limits<double>::infinity());back.emplace_back(row.size(),0);
 for(std::size_t k=0;k<row.size();++k){auto e=emission(row[k],rate);if(!j){dp[j][k]=e;continue;}for(std::size_t h=0;h<p.board[j-1].size();++h){auto& a=p.board[j-1][h];if(link(a,row[k],rate).kind==Edge::conflict)continue;double v=dp[j-1][h]+e-cost(a,row[k]);if(v>dp[j][k]){dp[j][k]=v;back[j][k]=h;}}}
 }
 p.selected.resize(p.board.size());p.selected.back()=std::max_element(dp.back().begin(),dp.back().end())-dp.back().begin();p.score=dp.back()[p.selected.back()];for(std::size_t j=p.selected.size()-1;j>0;--j)p.selected[j-1]=back[j][p.selected[j]];
 Frame covered=0;std::vector<Frame> seg;auto flush=[&]{if(seg.size()>=2)p.segments.push_back({seg});seg.clear();};
 for(std::size_t j=0;j<p.selected.size();++j){auto& c=p.board[j][p.selected[j]];if(j){auto& a=p.board[j-1][p.selected[j-1]];auto l=link(a,c,rate);p.links.push_back(l);if(l.kind!=Edge::coherent||a.owned.end!=c.owned.begin)flush();}if(!c.source){flush();continue;}covered=checked_add(covered,c.owned.end-c.owned.begin);for(auto t:c.matched)if(t>=c.owned.begin&&t<c.owned.end){if(!seg.empty()){if(t<=seg.back())throw std::invalid_argument("nonmonotonic path");double d=double(t-seg.back()),period=60.*rate/c.bpm;if(d<.65*period||d>1.35*period)flush();}seg.push_back(t);}}flush();p.coverage=double(covered)/(extent.end-extent.begin);return p;
}
inline Path phase_path(const View& v,unsigned rate){
 validate_track(v.track,v.global,v.local,rate);auto extent=v.global.observations.at(0).decoded;
 if(v.track.choices.size()!=v.local.size())throw std::invalid_argument("window count");
 std::vector<std::vector<SliceChoice>> board;
 for(std::size_t j=0;j<v.local.size();++j){auto& w=v.local[j];auto& c=v.track.choices[j];if(w.support.begin!=c.support.begin||w.support.end!=c.support.end||!(w.parent==v.track.observation))throw std::invalid_argument("window identity");board.push_back({{c.support,c.owned,std::nullopt,0,{}, {}}});for(auto& x:w.analysis.pulses){auto e=measure(x,w.analysis.onsets.at(0),w.support,rate);if(e.score>=.58)board.back().push_back({c.support,c.owned,x.id,x.bpm,e,x.matched});}}
 return solve(std::move(board),rate,extent);
}
} // namespace
