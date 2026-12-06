#pragma once
#include "rhythm_board.hpp"
namespace smart_tempo::rhythm_r1 {
// Local observations refer back to the original decoded run. Windows overlap
// for temporal context; their scores are NOT independent or additive evidence.
struct LocalSlice {
    Identity parent;
    Span support;
    ResearchResult analysis;
};
// Both window schedules must validate before binary-searching feature centers.
// A single analyze() board has one analysis identity and distinct parents.
inline void validate_local_parents(const Features& f,const ResearchResult& g,const Checkpoint& checkpoint={}){
 validate_features(f,true,checkpoint);validate_research_board(g,f.rate,{},checkpoint);
 if(g.observations.size()!=f.runs.size()||g.onsets.size()!=f.runs.size())throw std::invalid_argument("local parent count");
 std::unordered_set<std::uint64_t> ids;
 for(std::size_t i=0;i<f.runs.size();++i){const auto& r=f.runs[i];const auto& o=g.observations[i];
  if(!o.id.analysis||!o.id.serial||o.id.analysis!=g.observations.front().id.analysis||!ids.insert(o.id.serial).second||o.decoded.begin!=r.decoded.begin||o.decoded.end!=r.decoded.end)throw std::invalid_argument("local parent identity/extent");
 }
}
inline std::vector<LocalSlice> local_pulses(const Features& features,
                                           const ResearchResult& global) {
    validate_local_parents(features,global);
    const Frame length=Frame(features.rate)*6, stride=Frame(features.rate)*3;
    std::vector<LocalSlice> out;
    for (std::size_t i=0;i<features.runs.size();++i) {
        const auto& run=features.runs[i];
        const auto& parent=global.observations[i];
        for (Frame start=run.decoded.begin;run.decoded.end-start>=stride;) {
            if(out.size()>=4096) throw std::length_error("local window budget exhausted");
            Frame end=start+std::min(length,run.decoded.end-start);
            auto lo=std::lower_bound(run.frames.begin(),run.frames.end(),start,[](const Feature& f,Frame t){return f.center<t;});
            auto hi=std::lower_bound(lo,run.frames.end(),end,[](const Feature& f,Frame t){return f.center<t;});
            // Every feature retains its actual sample center. The decoded extent
            // remains the ORIGINAL run because FFT context may cross window edges.
            Features view{features.rate,features.channels,features.fft_size,features.hop,0,{{run.decoded,{lo,hi}}}};
            auto local=analyze(view,checked_add(parent.id.analysis,out.size()+1));
            out.push_back({parent.id,{start,end},std::move(local)});
            if(end==run.decoded.end) break;
            start=checked_add(start,stride);
        }
    }
    return out;
}
} // namespace
