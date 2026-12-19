$ErrorActionPreference = 'Stop'

# Fail closed: the diagnostic batch menu must not reach a writer, even when
# the ordinary Auto-write preference is enabled. No personal audio used here.
$menu = Get-Content 'src/foo_smart_tempo/bpm_contextmenu_item.cpp' -Raw
$worker = Get-Content 'src/foo_smart_tempo/bpm_auto_analysis_thread.cpp' -Raw
$results = Get-Content 'src/foo_smart_tempo/bpm_result_dialog.cpp' -Raw
$header = Get-Content 'src/foo_smart_tempo/bpm_result_dialog.h' -Raw
$factory = Get-Content 'src/foo_smart_tempo/bpm_analyzer_factory.cpp' -Raw

function Require-Literal([string]$source, [string]$pattern, [string]$message) {
    if (-not $source.Contains($pattern)) { throw $message }
}

Require-Literal $menu 'run_batch_dry_run(p_data);' 'Missing diagnostic context dispatch'
Require-Literal $menu 'bpm_auto_analysis_thread>(p_data, false, true)' 'Diagnostic analysis not explicitly non-writing'
Require-Literal $worker 'm_batchDryRunMode(p_batchDryRunMode || p_v3PreviewMode)' 'Worker did not retain diagnostic flag or force preview no-write'
if (-not [regex]::IsMatch($worker, 'm_analysisElapsedSeconds,\s*m_batchDryRunMode,\s*m_v3PreviewMode,\s*std::move\(m_v3_review_candidates\)\);')) { throw 'Worker did not transfer both no-write and preview flags' }
Require-Literal $worker '!m_batchDryRunMode' 'Worker did not separate normal analysis path'
Require-Literal $header 'bool m_batchDryRunMode = false;' 'Result dialog diagnostic mode missing'
Require-Literal $results 'if (bpm_config_auto_write_tag && !m_batchDryRunMode)' 'Auto-write not bypassed'
Require-Literal $results 'if (m_batchDryRunMode) return 0; // Secondary hard guard: no tag dispatch.' 'Manual writer not protected'
Require-Literal $results 'if (updateButton != nullptr) ::EnableWindow(updateButton, FALSE);' 'Update action still enabled'
Require-Literal $results 'DIAGNOSTIC / NO WRITE' 'Results do not identify write-safety mode'
Require-Literal $results 'DIAGNOSTIC MODE: tag writes and playlist edits disabled.' 'Diagnostic safety label missing'
Require-Literal $results 'void bpm_result_dialog::ApplyMeasuredCandidateSelection(' 'Selection callback absent'
Require-Literal $results 'void bpm_result_dialog::ScaleSelectionBPM(' 'Scale callback absent'

# Three independently controlled paths: unmatched creation, review collection,
# review playlist reconciliation. None may activate for diagnostic batches.
$playlistGuard = '!m_measuredCandidateInspectionMode && !m_batchDryRunMode &&'
if (($worker.Split(@($playlistGuard), [StringSplitOptions]::None).Count - 1) -ne 3) {
    throw 'Expected exactly three protected playlist paths'
}

# Writer hard guard must occur BEFORE the write dispatcher, not after it.
$onOk = $results.IndexOf('LRESULT bpm_result_dialog::OnOK(')
$guard = $results.IndexOf('if (m_batchDryRunMode) return 0; // Secondary hard guard', $onOk)
$update = $results.IndexOf('smart_tempo::tag_write::safe_update_info_async(', $onOk)
$nextHandler = $results.IndexOf('LRESULT bpm_result_dialog::OnCancel(', $onOk)
if ($onOk -lt 0 -or $guard -lt 0 -or $update -lt 0 -or
    $nextHandler -lt 0 -or $guard -ge $update -or $update -ge $nextHandler) {
    throw 'Diagnostic guard not before results writer dispatch'
}


# Verify guards at the beginning of all result mutation entrypoints.
function Require-EarlyDiagnosticGuard([string]$source, [string]$method, [string]$guard) {
    $signature = [regex]::Escape('bpm_result_dialog::' + $method)
    $pattern = '(?s)\b' + $signature + '\s*\([^)]*\)\s*\{\s*' + [regex]::Escape($guard)
    if (-not [regex]::IsMatch($source, $pattern)) {
        throw "Diagnostic guard missing or late in $method"
    }
}
foreach ($handler in @('OnOK', 'OnManualBpmClicked', 'OnMeasuredCandidatesClicked')) {
    Require-EarlyDiagnosticGuard $results $handler 'if (m_batchDryRunMode) return 0;'
}
foreach ($handler in @('ApplyMeasuredCandidateSelection', 'ScaleSelectionBPM')) {
    Require-EarlyDiagnosticGuard $results $handler 'if (m_batchDryRunMode) return;'
}
foreach ($method in @('EnableScaleBPMButtons', 'EnableMeasuredCandidatesButton')) {
    $signature = [regex]::Escape('bpm_result_dialog::' + $method)
    $pattern = '(?s)\b' + $signature + '\s*\([^)]*\)\s*\{\s*if \(m_batchDryRunMode\)\s*\{'
    if (-not [regex]::IsMatch($results, $pattern)) {
        throw "Diagnostic control re-enable guard missing in $method"
    }
}
# The added native V3 preview is deliberately a separate, read-only path.
Require-Literal $menu 'bpm_auto_analysis_thread>(p_data, false, true, true)' 'V3 preview did not use explicit no-write mode'
Require-Literal $worker 'm_measuredCandidateInspectionMode(p_measuredCandidateInspectionMode && !p_v3PreviewMode)' 'Preview could open an editable candidate dialog'
Require-Literal $worker 'm_suppress_write_results.assign(total, m_v3PreviewMode ? 1 : 0);' 'Preview rows not initially write-suppressed'
Require-Literal $worker 'm_batchDryRunMode && !m_v3PreviewMode' 'Preview could pollute original comparator observer'
Require-Literal $results 'm_batchDryRunMode(p_batchDryRunMode || p_v3PreviewMode)' 'Result dialog did not force preview no-write'
Require-Literal $factory 'diag_.suppress_write=true;' 'Preview analyzer can emit a writable diagnostic'
Require-Literal $factory 'if(!decoder->run(chunk,abort))break;' 'Preview missing actual decoder EOF'
Require-EarlyDiagnosticGuard $results 'SaveListLayout' 'if (m_v3PreviewMode) return;'
Require-EarlyDiagnosticGuard $results 'SaveWindowPlacement' 'if (m_v3PreviewMode) return;'
Require-Literal $factory 'preview::evaluate(r, raw, measured, cp)' 'Preview omitted same-capture decision'
Require-Literal $factory 'preview::measured_source(result, d.view, *d.source)' 'Preview lost source provenance'
Require-Literal $factory 'session->finish_decoder_eof(' 'Preview bypasses decoder extent contract'
Require-Literal $factory 'return std::make_unique<ModernBpmAnalyzer>(' 'Default analyzer changed'
Require-Literal $factory 'source->bpm!=d.bpm' 'Preview missing exact measured source check'
$preview = $worker.IndexOf('if (m_v3PreviewMode) {', $worker.IndexOf('const metadb_handle_ptr p_item = m_tracks[index];'))
$previewEnd = $worker.IndexOf('} else {', $preview)
if ($preview -lt 0 -or $previewEnd -le $preview) { throw 'Missing isolated preview dispatch' }
$previewBranch = $worker.Substring($preview, $previewEnd - $preview)
Require-Literal $previewBranch 'analyzer->analyze(p_item,status,m_abort);' 'Preview passed routing or reference inputs'
Require-Literal $previewBranch 'm_suppress_write_results[index]=1;' 'Preview result can become writable'
Require-Literal $worker '} else if (!m_v3PreviewMode) {' 'Preview still removes selected audio with missing cached metadata'
$native = Get-Content 'src/foo_smart_tempo/v3_native_input.h' -Raw
$probe = Get-Content 'tests/smart_tempo_ci_probe.cpp' -Raw
$start = $probe.IndexOf('if (g_ci_preview) {')
$end = $probe.IndexOf('if (!write_native_supplemental_marker()', $start)
if ($start -lt 0 -or $end -le $start) { throw 'Preview dispatch missing' }
$dispatch = $probe.Substring($start, $end - $start)
if ($dispatch -match 'g_path_to_handles_simple|load_info_multi|hint_reader|input_helper') {
    throw 'Preview driver must not submit metadata hints'
}
Require-Literal $dispatch 'decoder->get_subsong(i)' 'Preview invented a subsong'
Require-Literal $dispatch 'selected.admit(track->get_path(), fb2k::noAbort)' 'Preview skipped actual handle admission'
$observer = Get-Content 'tests/ci_bpm_oracle_sink.h' -Raw
$fixtureGate = Get-Content 'tests/ci_fixture_allowlist.h' -Raw
Require-Literal $dispatch 'batch = smart_tempo::ci_fixture::balanced_first(g_ci_fixture)' 'Preview selection scope lost'
Require-Literal $dispatch 'slot < (batch ? 40u : 1u)' 'Preview lost fixed selection extent'
Require-Literal $dispatch 'carrier = batch ? smart_tempo::ci_fixture::balanced_slot(g_ci_fixture, slot) : g_ci_fixture;' 'Preview lost selected file binding'
Require-Literal $fixtureGate 'if (!balanced_first(first) || slot >= 40) return {};' 'Pilot accepts arbitrary sibling files'
Require-Literal $dispatch '!fixture.matches(carrier.c_str())' 'Preview did not check physical fixture identity'
Require-Literal $dispatch '!verified.matches(carrier.c_str())' 'Preview did not verify host mapping identity'
Require-Literal $dispatch '!selected.matches(carrier.c_str())' 'Preview lost physical identity check'
Require-Literal $worker 'm_bpm_results,m_suppress_write_results,m_method_results,m_tracks,m_error_results' 'Preview observer lost the selection or layer values'
Require-Literal $observer 'tracks.get_count()!=bpm.size()' 'Preview result extent is not bound to the selection'
Require-Literal $observer 'batch ? bpm.size()!=40 : bpm.size()>2' 'Preview result cardinality escaped its scope'
Require-Literal $observer 'expected=smart_tempo::ci_fixture::balanced_slot(fixture,i)' 'Preview results lost slot order'
Require-Literal $observer 'selected.admit(tracks[i]->get_path(),fb2k::noAbort)' 'Preview observer does not admit the selected track'
Require-Literal $observer '!selected.matches(expected.c_str())' 'Preview observer accepts a different file'
Require-Literal $dispatch 'menu_helpers::run_command_context(guid_v3_preview_bpm,pfc::guid_null,tracks)' 'Preview bypassed menu'
Require-Literal $factory 'input.admit(track->get_path(), abort)' 'Preview did not check actual selected handle'
Require-Literal $factory 'input.open_decoder(abort)' 'Preview bypassed admitted decoder'
Require-Literal $factory 'if (!input.unchanged())' 'Preview missing EOF identity verification'
if ($native -match 'g_get_canonical_path\(\s*path\s*,|g_get_display_path|archive_aware') {
    throw 'Preview must not remap an arbitrary selection or accept display/archive paths'
}
Require-Literal $native 'filesystem::g_get_canonical_path(anchor.get_ptr(), host)' 'Host provider lacks independent anchor'
Require-Literal $native 'std::strcmp(check.get_ptr(), anchor.get_ptr()) != 0' 'Host provider lost native round trip'
Require-Literal $native 'selected.get_ptr() != trusted.get_ptr()' 'Untrusted URI provider'
Require-Literal $native 'selected->is_remote(path)' 'Remote host selection allowed'
Require-Literal $native 'api->getNativePath(path, abort)' 'Host mapping lacks native SDK service'
Require-Literal $native 'std::strcmp(inverse.get_ptr(), path) != 0' 'Host alias admission'
Require-Literal $dispatch 'verified.admit(global.get_ptr(), fb2k::noAbort)' 'Host-selected URI no longer exercised'
Require-Literal $dispatch 'handle_create(selection, id)' 'Host-selected handle missing'
Require-Literal $native 'foobar2000_io::extract_native_path(path, native)' 'Preview admitted a non-native selection'
Require-Literal $native 'if (!local_drive(wide.get_ptr()))' 'Preview admitted a remote drive or device'
Require-Literal $native 'if (!same_final_path())' 'Preview skipped final physical path check'
Require-Literal $native 'provider.get_ptr() != local_.get_ptr()' 'Preview no longer pins the SDK local provider'
Require-Literal $native 'local_->is_our_path(canonical.get_ptr())' 'Preview no longer admits only the native filesystem'
Require-Literal $native 'filesystem::g_is_remote_or_unrecognized(canonical.get_ptr())' 'Preview no longer rejects remote or unrecognized filesystem'
Require-Literal $native 'foobar2000_io::extract_native_path(canonical.get_ptr(), extracted)' 'Preview missing SDK local round trip'
Require-Literal $native 'local_->open(file_service, canonical.get_ptr(), filesystem::open_mode_read, abort)' 'Preview lacks direct read-only SDK service'
Require-Literal $native 'file_service->get_size(abort) != bytes' 'Preview lacks carrier extent validation'
Require-Literal $native 'file_service->get_position(abort) != 0' 'Preview decoder source does not start at zero'
Require-Literal $native 'input_entry::g_open_for_decoding(decoder,file_service,canonical.get_ptr(),abort,false);' 'Preview decoder is not bound to admitted SDK path'
Require-Literal $factory 'V3 input | ' 'Preview input rejection not distinguished from acoustic hold'
Require-Literal $factory 'V3 baseline preview | hold ' 'Preview does not disclose actual terminal hold reason'
Write-Host 'V3_PREVIEW_NO_WRITE_SOURCE_CONTRACT=PASS'
Write-Host 'DRY_RUN_NO_WRITE_ENTRYPOINT_CONTRACT=PASS'

Write-Host 'DRY_RUN_NO_WRITE_SOURCE_CONTRACT=PASS'
