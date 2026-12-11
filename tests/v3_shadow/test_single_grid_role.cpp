#include "rhythm_single_grid_role.hpp"
#include <iostream>
#include <vector>
using namespace smart_tempo::rhythm_single_grid_role;
struct Event {std::uint64_t frame;double rms;};
struct Cancelled {};
struct Poll {unsigned ticks=0,stop=0;void check(){if(stop&&ticks>=stop)throw Cancelled{};}void tick(){++ticks;check();}};
int main(){unsigned n=0;auto check=[&](bool ok,const char* why){if(!ok)throw std::runtime_error(why);++n;};
 try{
 for(std::uint64_t extent=4;extent<40;++extent){
  for(std::size_t i=0;i<=4;++i)check(quarter_boundary(17,17+extent,i)==17+i*extent/4,"exact partition");
 }
 const auto max=std::numeric_limits<std::uint64_t>::max();
 check(quarter_boundary(0,max,4)==max,"no overflow");
 check(quarter_boundary(max-7,max,3)==max-2,"absolute clock");
 std::vector<Event> events;std::vector<std::uint64_t> own,rival;
 for(std::uint64_t f=17;f<58;++f){events.push_back({f,1.});if(f%4!=0)own.push_back(f);if(f%4==1)rival.push_back(f);}
 Poll p;check(observed_dominance(events,own,rival,17,58,p),"positive dominance on uneven capture");
 check(!observed_dominance(events,rival,own,17,58,p),"reverse rejected");
 check(!observed_dominance(events,own,own,17,58,p),"tie rejected");
 auto single=own;single.erase(std::remove_if(single.begin(),single.end(),[](auto f){return f>=37&&f<47;}),single.end());
 check(!observed_dominance(events,single,rival,17,58,p),"missing quarter rejected");
 auto invalid=[&](const auto& a,const auto& b,const auto& e){try{(void)observed_dominance(e,a,b,17,58,p);}catch(const std::invalid_argument&){return true;}return false;};
 auto foreign=own;foreign.push_back(58);check(invalid(foreign,rival,events),"foreign last frame rejected");
 auto duplicate=own;duplicate.insert(duplicate.begin(),duplicate.front());check(invalid(duplicate,rival,events),"duplicate match rejected");
 auto bad_events=events;bad_events[2].frame=bad_events[1].frame;check(invalid(own,rival,bad_events),"duplicate observation rejected");
 auto absent=events;absent.erase(absent.begin());check(invalid(own,rival,absent),"missing observed source rejected");
 Poll c{0,3};bool cancelled=false;try{(void)observed_dominance(events,own,rival,17,58,c);}catch(const Cancelled&){cancelled=true;}check(cancelled,"cancellable");
 // Actual measured phase profiles for each of the four possible tail lengths.
 for(unsigned tail=0;tail<4;++tail){std::vector<Event> pulse;const std::uint64_t end=96000+tail;
  for(std::uint64_t f=0;f<end;f+=2000)pulse.push_back({f,1.});
  std::vector<std::uint64_t> widths;
  auto score=[&](double total,double matched,double,std::uint64_t width,double,unsigned){widths.push_back(width);return matched/total;};
  const auto result=profile(pulse,0,end,120.,4000,p,score);
  check(widths.size()==4,"all quarters evaluated");
  check(widths[0]+widths[1]+widths[2]+widths[3]==end,"no lost tail frames");
  for(auto v:result)check(v==1.,"stable pulse unchanged");
 }
 std::cout<<"TOTAL "<<n<<" PASS\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
