#pragma once
#include <array>
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <stdexcept>
#include <vector>
namespace smart_tempo::rhythm_layers {
// Descriptive evidence on exclusive observed events, not instrument identity.
// A shared onset cannot support either exclusive spectral model.
struct Separation {
 std::size_t count[2][2]{}; // chronological half, pulse
 double distance[2]{},accuracy[2][2]{}; // training-half distance, held-out class recall
 bool measured=false,distinct=false;
};
template<class Events> Separation layer_separation(const std::vector<std::uint64_t>& a,
 const std::vector<std::uint64_t>& b,const Events& events,std::uint64_t begin,std::uint64_t end,
 const std::function<void()>& checkpoint={}){
 if(begin>=end)throw std::invalid_argument("layer extent");
 using Spectrum=std::array<double,6>;
 std::size_t work=0;auto poll=[&]{if(checkpoint&&++work%64==0)checkpoint();};if(checkpoint)checkpoint();
 const auto mid=begin+(end-begin)/2;
 for(std::size_t i=0;i<events.size();++i){poll();const auto& e=events[i];
  if(e.frame<begin||e.frame>=end||(i&&events[i-1].frame>=e.frame))throw std::invalid_argument("layer event order or extent");
  for(double x:e.flux)if(!std::isfinite(x)||x<0)throw std::invalid_argument("layer spectrum");}
 for(const auto* grid:{&a,&b})for(std::size_t i=0;i<grid->size();++i){poll();
  if((*grid)[i]<begin||(*grid)[i]>=end||(i&&(*grid)[i-1]>=(*grid)[i]))throw std::invalid_argument("layer match order or extent");}
 Separation out;Spectrum means[2][2]{};
 // Twice scan exact candidate/event identities, once to learn centroids and
 // once to predict the opposite half. No retained duplicate spectral board.
 auto visit=[&](auto consume){std::size_t i=0,j=0,k=0;
  while(i<a.size()||j<b.size()){poll();unsigned lane=0;bool shared=false;std::uint64_t t;
   if(j==b.size()||(i<a.size()&&a[i]<b[j]))t=a[i++];
   else if(i==a.size()||b[j]<a[i]){t=b[j++];lane=1;}
   else{t=a[i++];++j;shared=true;}
   while(k<events.size()&&events[k].frame<t){poll();++k;}
   if(k==events.size()||events[k].frame!=t)throw std::invalid_argument("unobserved layer match");
   if(shared)continue;
   const auto& flux=events[k].flux;double peak=0;for(double v:flux)peak=std::max(peak,v);
   if(peak<=1e-12)continue;
   Spectrum x{};double total=0;for(std::size_t n=0;n<x.size();++n){x[n]=flux[n]/peak;total+=x[n];}
   for(double& v:x)v/=total;
   consume(unsigned(t>=mid),lane,x);
  }};
 visit([&](unsigned h,unsigned c,const Spectrum& x){++out.count[h][c];for(std::size_t n=0;n<x.size();++n)means[h][c][n]+=x[n];});
 for(unsigned h=0;h<2;++h)for(unsigned c=0;c<2;++c)if(out.count[h][c]<4){if(checkpoint)checkpoint();
 return out;}
 auto distance=[](const Spectrum& x,const Spectrum& y){double sum=0;for(std::size_t n=0;n<x.size();++n)sum+=std::abs(x[n]-y[n]);return .5*sum;};
 for(unsigned h=0;h<2;++h){for(unsigned c=0;c<2;++c)for(double& x:means[h][c])x/=out.count[h][c];out.distance[h]=distance(means[h][0],means[h][1]);}
 visit([&](unsigned h,unsigned c,const Spectrum& x){const auto& fit=means[1-h];
  if(distance(x,fit[c])+1e-12<distance(x,fit[1-c]))out.accuracy[h][c]+=1;});
 out.measured=true;out.distinct=true;
 for(unsigned h=0;h<2;++h){out.distinct=out.distinct&&out.distance[h]>=.20;
  for(unsigned c=0;c<2;++c){out.accuracy[h][c]/=out.count[h][c];out.distinct=out.distinct&&out.accuracy[h][c]>=.80;}}
 if(checkpoint)checkpoint();
 return out;
}
} // namespace
