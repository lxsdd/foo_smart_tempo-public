#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>
#include <stdexcept>
#include <vector>
namespace smart_tempo::rhythm_stationary_floor {
// Acoustic evidence only: a bounded, stationary quiet floor is not proof
// of an absent rhythm. The original event/candidate inventories stay intact.
struct Witness { std::size_t begin,end; double peak,median,mad,left,right; };
inline double middle(std::vector<double>& v){
    std::sort(v.begin(),v.end());
    return (v[(v.size()-1)/2]+v[v.size()/2])/2;
}
template<class Tick>
std::optional<Witness> observe(const std::vector<double>& rms,unsigned rate,std::size_t hop,Tick tick){
    if(rate<8000||rate>192000||hop!=rate/200)throw std::invalid_argument("floor geometry");
    const std::size_t width=(2*rate+hop-1)/hop,margin=(3*rate+hop-1)/hop;
    const std::size_t stride=std::max<std::size_t>(1,rate/(10*hop));
    const std::size_t separation=(2*std::size_t(.045*rate))/hop;
    for(double x:rms){tick();if(!std::isfinite(x)||x<0)throw std::invalid_argument("floor RMS");}
    if(rms.size()<2*margin+width)return std::nullopt;
    auto reference=[&](std::size_t a,std::size_t b){
        std::array<std::size_t,3> chosen{};double second=0;
        for(std::size_t k=0;k<chosen.size();++k){
            std::size_t best=b;double peak=1e-12;
            for(auto j=a;j<b;++j){
                tick();if(rms[j]<=peak)continue;
                bool apart=true;
                for(std::size_t n=0;n<k;++n)
                    if(std::max(j,chosen[n])-std::min(j,chosen[n])<=separation)apart=false;
                if(apart){best=j;peak=rms[j];}
            }
            if(best==b)return 0.;
            chosen[k]=best;if(k==1)second=peak;
        }
        return second;
    };
    std::vector<double> work;work.reserve(width);
    for(auto i=margin;i<=rms.size()-margin-width;i+=stride){
        tick();work.assign(rms.begin()+i,rms.begin()+i+width);
        const double peak=*std::max_element(work.begin(),work.end()),median=middle(work);
        for(auto& x:work){tick();x=std::abs(x-median);}
        const double mad=middle(work);
        if(peak>median+8*mad+1e-12)continue;
        const auto end=i+width;
        const double left=reference(i-width,i),right=reference(end,end+width);
        if(std::min(left,right)>1e-12&&peak<=.1*std::min(left,right))
            return Witness{i,end,peak,median,mad,left,right};
    }
    return std::nullopt;
}
} // namespace
