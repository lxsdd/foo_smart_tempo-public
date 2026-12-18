#include "rhythm_features.hpp"
#include <cstring>
#include <iostream>
using namespace smart_tempo::rhythm_r1;
namespace {
unsigned passed=0;
void check(bool value,const char* name){if(!value)throw std::runtime_error(name);++passed;std::cout<<"PASS "<<name<<'\n';}
template<class F> void reject(F f,const char* name){bool caught=false;try{f();}catch(const std::invalid_argument&){caught=true;}check(caught,name);}
bool identical(double a,double b){return std::memcmp(&a,&b,sizeof(double))==0;}
bool identical(const Features& a,const Features& b){
 if(a.rate!=b.rate||a.channels!=b.channels||a.fft_size!=b.fft_size||a.hop!=b.hop||a.read_frames!=b.read_frames||a.runs.size()!=b.runs.size())return false;
 for(std::size_t j=0;j<a.runs.size();++j){auto& x=a.runs[j];auto& y=b.runs[j];if(x.decoded.begin!=y.decoded.begin||x.decoded.end!=y.decoded.end||x.frames.size()!=y.frames.size())return false;
  for(std::size_t i=0;i<x.frames.size();++i){auto& f=x.frames[i];auto& g=y.frames[i];if(f.center!=g.center||!identical(f.rms,g.rms))return false;for(std::size_t k=0;k<bands;++k)if(!identical(f.flux[k],g.flux[k]))return false;}}
 return true;
}
// Deliberately independent window-by-window reference, using the original
// direct FFT and the original accumulation order; no planned scratch reuse.
Features direct(const std::vector<float>& pcm,unsigned rate,unsigned channels,Frame first){
 const auto frames=pcm.size()/channels;std::size_t n=256;while(n<rate*.025)n*=2;auto hop=std::max<std::size_t>(1,rate/200);
 Features out{rate,channels,n,hop,frames,{{{first,first+frames},{}}}};std::vector<double> prev(n/2+1),win(n);
 for(std::size_t i=0;i<n;++i)win[i]=.5-.5*std::cos(2*pi*i/(n-1));
 for(std::size_t start=0;start+n<=frames;start+=hop){std::vector<std::complex<double>> a(n);std::vector<double> mag(n/2+1);double energy=0;
  for(unsigned c=0;c<channels;++c){for(std::size_t i=0;i<n;++i){double v=pcm[(start+i)*channels+c];energy+=v*v;a[i]=v*win[i];}fft(a);for(std::size_t k=1;k<mag.size();++k)mag[k]+=std::norm(a[k]);}
  Feature f{};f.center=first+start+n/2;f.rms=std::sqrt(energy/(n*channels));constexpr std::array<double,5> edges{100,250,600,1500,4000};std::array<unsigned,bands> counts{};
  for(std::size_t k=1;k<mag.size();++k){double hz=double(k)*rate/n;auto b=std::upper_bound(edges.begin(),edges.end(),hz)-edges.begin();double v=std::log1p(100*std::sqrt(mag[k]/channels)/n);if(start)f.flux[b]+=std::max(0.0,v-prev[k]);prev[k]=v;++counts[b];}
  for(std::size_t b=0;b<bands;++b)if(counts[b])f.flux[b]/=counts[b];
  out.runs[0].frames.push_back(f);
 }
 return out;
}
std::vector<float> signal(unsigned rate,unsigned channels){std::vector<float> pcm((rate/8+37)*channels);std::uint32_t seed=1234567;for(std::size_t i=0;i<pcm.size();++i){seed=1664525u*seed+1013904223u;pcm[i]=float(int(seed>>16)-32768)/65536.f;if(i/channels>rate/16&&i/channels<rate/12)pcm[i]=0;}return pcm;}
}
int main(){try{
 for(std::size_t n:{2,4,256,512,1024,2048,4096,8192}){FftPlan plan(n);for(unsigned pass=0;pass<3;++pass){std::vector<std::complex<double>> a(n);for(std::size_t i=0;i<n;++i)if(pass!=1)a[i]={double(int(i%31)-15)*.01,double(int(i%17)-8)*.02};if(pass==2)for(auto& x:a)x*=.125;auto b=a;fft(a);plan.apply(b);bool same=true;for(std::size_t i=0;i<n;++i)same=same&&identical(a[i].real(),b[i].real())&&identical(a[i].imag(),b[i].imag());check(same,"direct/planned FFT exact complex parity");}}
 for(auto n:{0,1,3,16384}){reject([&]{FftPlan p(n);},"invalid plan size");}FftPlan p(256);std::vector<std::complex<double>> wrong(255);reject([&]{p.apply(wrong);},"wrong transform extent");
 for(unsigned rate:{8000,16000,22050,44100,48000,96000,192000})for(unsigned ch:{1,2,8}){auto pcm=signal(rate,ch);auto want=direct(pcm,rate,ch,17);Extractor a(rate,ch),b(rate,ch);auto count=pcm.size()/ch;a.push(17,pcm.data(),count);for(std::size_t i=0;i<count;){auto n=std::min<std::size_t>(137,count-i);b.push(17+i,pcm.data()+i*ch,n);i+=n;}check(identical(want,a.finish()),"direct/streaming feature exact parity");check(identical(want,b.finish()),"irregular block feature exact parity");}
 auto pcm=signal(16000,2);auto count=pcm.size()/2;Extractor gap(16000,2);gap.push(0,pcm.data(),count);gap.push(count+123,pcm.data(),count);auto a=direct(pcm,16000,2,0),b=direct(pcm,16000,2,count+123);a.read_frames+=b.read_frames;a.runs.push_back(std::move(b.runs[0]));check(identical(a,gap.finish()),"gap resets spectral history and scratch");
 Extractor capped(16000,2,1);bool limit=false;try{capped.push(0,pcm.data(),count);}catch(const std::length_error&){limit=true;}check(limit,"feature limit unchanged");bool closed=false;try{(void)capped.finish();}catch(const std::logic_error&){closed=true;}check(closed,"budget failure poisons extractor");
 std::cout<<"TOTAL "<<passed<<"/"<<passed<<'\n';return 0;
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
