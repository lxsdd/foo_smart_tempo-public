#pragma once
// Only the qualification overlay includes this header. The observer retains
// value-owned evidence from the very same pulse, pause and grid computation
// used by the product. No second decode, board, tempo estimate or label.
#include "../v3_shadow/rhythm_preview.hpp"
#include "../v3_shadow/rhythm_pause_conflict.hpp"
#include "../v3_shadow/rhythm_receipt_buffer.hpp"
#include <iomanip>
#include <locale>

namespace smart_tempo::preview_receipt {
struct Evidence {
    rhythm_preview::Decision decision;
    rhythm_pause_trial::Trial pause;
    rhythm_pause_conflict::Report active;
};

inline void write(std::ostream& out, const rhythm_r5f::ShadowResult& r,
                  const Evidence& proof, const rhythm_r5f::Checkpoint& cp, std::size_t limit) {
    const auto& d = proof.decision;
    if ((d.source && d.layers) || (!d.source && d.bpm != 0))
        throw std::invalid_argument("preview scalar/layer conflict");
    auto candidate = [&](unsigned view, rhythm_r5f::Identity id, double bpm) {
        const auto& pulse = rhythm_preview::measured_source(r, view, id);
        if (pulse.bpm != bpm)
            throw std::invalid_argument("preview candidate drift");
        out << '[' << view << ',' << id.analysis << ',' << id.serial << ',' << bpm << ']';
    };

    out << std::setprecision(17) << ",\"preview_evidence\":{\"schema\":\"v3-preview-v1\",\"route\":\""
        << rhythm_preview::name(d.route) << "\",\"scalar\":";
    if (d.source) candidate(d.view, *d.source, d.bpm);
    else out << "null";
    out << ",\"layers\":";
    if (d.layers) {
        const auto& pair = *d.layers;
        if (pair.a == pair.b || d.route != rhythm_preview::Route::base)
            throw std::invalid_argument("preview layer provenance");
        out << '[';
        candidate(4, pair.a, pair.bpm_a);
        out << ',';
        candidate(4, pair.b, pair.bpm_b);
        out << ']';
    } else out << "null";

    // The audited receipt already carries all eight global match inventories.
    // Append only the pause and active-region ledgers needed for PCM replay.
    rhythm_r6c::ReceiptBuffer rows(limit, cp);
    rows.stream().imbue(std::locale::classic());
    rows.stream() << std::setprecision(17);
    const auto& events = r.views.at(4).global.onsets.at(0);
    rhythm_pause_trial::write(rows.stream(), proof.pause, events);
    rhythm_pause_conflict::write(rows.stream(), proof.active, events);
    out << ",\"rows\":\"";
    for (unsigned char ch : rows.finish()) {
        if (ch == '\n') out << "\\n";
        else if (ch < 32 || ch > 126 || ch == '"' || ch == '\\')
            throw std::invalid_argument("preview row character");
        else out << static_cast<char>(ch);
    }
    out << "\"}";
}
}
