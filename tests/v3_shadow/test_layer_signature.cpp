#include "rhythm_layer_signature.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_layers;
struct Event {std::uint64_t frame;std::array<double,6> flux;};
unsigned passed=0,failed=0;
void check(bool v,const char* s){std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';v?++passed:++failed;}
template<class F> void reject(F fn,const char* s){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,s);}
int main(){try{
 std::vector<std::uint64_t> a,b;std::vector<Event> ev;
 for(unsigned i=0;i<24;++i){const auto t=i*100ULL;a.push_back(t);b.push_back(t+40);ev.push_back({t,{1,0,0,0,0,0}});ev.push_back({t+40,{0,0,0,1,0,0}});}
 auto x=layer_separation(a,b,ev,0,2400);check(x.distinct&&x.measured&&x.distance[0]==1&&x.distance[1]==1,"two repeating exclusive spectra");
 check(x.count[0][0]==12&&x.count[1][1]==12&&x.accuracy[0][0]==1&&x.accuracy[1][1]==1,"both held-out class recalls and counts");
 auto same=ev;for(std::size_t i=0;i<same.size();++i)same[i].flux={double(i+1),0,0,0,0,0};x=layer_separation(a,b,same,0,2400);check(x.measured&&!x.distinct&&x.distance[0]==0&&x.accuracy[0][0]==0,"amplitude alone not separate layers");
 auto flip=ev;for(std::size_t i=24;i<flip.size();++i)std::swap(flip[i].flux[0],flip[i].flux[3]);x=layer_separation(a,b,flip,0,2400);check(x.measured&&!x.distinct&&x.accuracy[0][0]==0,"changing timbres fail opposite half prediction");
 auto shared=b;shared.push_back(a[0]);std::sort(shared.begin(),shared.end());x=layer_separation(a,shared,ev,0,2400);check(x.distinct&&x.count[0][0]==11&&x.count[0][1]==12,"shared event excluded from both models");
 x=layer_separation(a,a,ev,0,2400);check(!x.measured&&x.count[0][0]==0,"identical grid cannot prove exclusive layers");
 auto sparse=b;sparse.erase(sparse.begin()+12,sparse.end());x=layer_separation(a,sparse,ev,0,2400);check(!x.measured&&!x.distinct,"localized second pulse insufficient");
 auto flat=ev;for(auto& e:flat)e.flux={};x=layer_separation(a,b,flat,0,2400);check(!x.measured,"zero spectral evidence not a model");
 auto loud=ev;for(auto& e:loud)for(auto& z:e.flux)z*=1e300;x=layer_separation(a,b,loud,0,2400);check(x.distinct,"normalized spectrum handles large finite amplitude");
 reject([&]{layer_separation(a,b,ev,0,0);},"invalid extent");auto bad=a;bad[1]++;reject([&]{layer_separation(bad,b,ev,0,2400);},"unobserved match");bad=a;bad[1]=bad[0];reject([&]{layer_separation(bad,b,ev,0,2400);},"duplicate match");auto broken=ev;broken[1]=broken[0];reject([&]{layer_separation(a,b,broken,0,2400);},"duplicate event");broken=ev;broken[0].flux[1]=-1;reject([&]{layer_separation(a,b,broken,0,2400);},"negative spectrum");
 unsigned calls=0;bool stopped=false;try{layer_separation(a,b,ev,0,2400,[&]{if(++calls==2)throw std::runtime_error("cancel");});}catch(const std::runtime_error&){stopped=true;}check(stopped&&layer_separation(a,b,ev,0,2400).distinct,"cancellation preserves source boards");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
