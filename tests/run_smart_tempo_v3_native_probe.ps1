#requires -Version 7.2
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('Win32','x64')][string]$Architecture,
  [Parameter(Mandatory)][string]$ComponentDll,
  [Parameter(Mandatory)][string]$CorpusRoot,
  [Parameter(Mandatory)][string]$OutputPath,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$EngineSha,
  [ValidateSet('v3','legacy')][string]$Variant='v3',
  [ValidatePattern('^[0-9a-f]{64}$')][string]$MusicManifestSha
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -cne 'true' -or -not $env:RUNNER_TEMP) { throw 'Disposable GitHub runner required' }
if (Get-Process foobar2000 -ErrorAction SilentlyContinue) { throw 'Unexpected pre-existing foobar2000 process' }
$spec = @{
  Win32 = @('https://www.foobar2000.org/files/foobar2000_v2.26.1.exe','849BC4424326DA81049746E9A2255A3A707E56B76CC69ED11714ED23C69ECE52',332,'x86')
  x64 = @('https://www.foobar2000.org/files/foobar2000-x64_v2.26.1.exe','72FE15A88B085EE4E49D68114E2BB9655000C2E0FDF40DCC128BBEF8BCAF3600',34404,'x64')
}[$Architecture]
function Assert-PE([string]$path,[int]$machine) {
  $b=[IO.File]::ReadAllBytes($path)
  if ($b.Length -lt 512 -or $b[0] -ne 77 -or $b[1] -ne 90) { throw "Not a PE image: $path" }
  $n=[BitConverter]::ToInt32($b,60)
  if ($n -lt 64 -or $n+6 -gt $b.Length -or [Text.Encoding]::ASCII.GetString($b,$n,4) -ne ("PE"+[char]0+[char]0) -or [BitConverter]::ToUInt16($b,$n+4) -ne $machine) { throw "Wrong PE architecture: $path" }
}
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class V3HostUi {
  public delegate bool Callback(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool EnumWindows(Callback cb, IntPtr p);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h, int id);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
  [DllImport("user32.dll", EntryPoint="IsWindow")] public static extern bool IsWindow(IntPtr h);
  [StructLayout(LayoutKind.Sequential)] private struct MemoryCounters {
    public uint cb, faults;
    public UIntPtr peakWorkingSet, workingSet, peakPagedPool, pagedPool, peakNonpagedPool, nonpagedPool, pagefile, peakPagefile;
  }
  [DllImport("kernel32.dll", EntryPoint="K32GetProcessMemoryInfo", SetLastError=true)]
  [return: MarshalAs(UnmanagedType.Bool)]
  private static extern bool MemoryInfo(IntPtr process, ref MemoryCounters counters, uint size);
  public static long PeakRss(IntPtr process) {
    var m = new MemoryCounters();
    m.cb = (uint)Marshal.SizeOf<MemoryCounters>();
    if (!MemoryInfo(process, ref m, m.cb)) throw new InvalidOperationException("Live host memory query failed");
    ulong peak = m.peakWorkingSet.ToUInt64(), current = m.workingSet.ToUInt64();
    if (current == 0 || peak < current || peak > long.MaxValue)
      throw new InvalidOperationException("Invalid live host working-set counters");
    return (long)peak;
  }
  public static IntPtr Find(int expected,string text) {
    IntPtr result=IntPtr.Zero;
    EnumWindows((h,p)=>{ uint pid; GetWindowThreadProcessId(h,out pid); if(pid!=(uint)expected)return true; var s=new StringBuilder(512); GetWindowText(h,s,s.Capacity); if(s.ToString().Contains(text)){result=h;return false;} return true; },IntPtr.Zero);
    return result;
  }
}
'@
# Measure while the exact launched process is still alive. Windows may
# discard working-set counters on exit; zero is not a measured peak.
function Read-LiveHostResource([Diagnostics.Process]$process,[Diagnostics.Stopwatch]$clock) {
  $process.Refresh()
  if ($process.HasExited) { throw 'Cannot measure an exited native host' }
  $rss=[V3HostUi]::PeakRss($process.Handle)
  $cpu=[double]$process.TotalProcessorTime.TotalMilliseconds
  $wall=[double]$clock.Elapsed.TotalMilliseconds
  $process.Refresh()
  if ($process.HasExited -or $rss -le 0 -or $cpu -lt 0 -or $wall -le 0) { throw 'Invalid live native host resource observation' }
  return @{ cpu_ms=$cpu; wall_ms=$wall; rss_bytes=[long]$rss }
}
function Stamp([string]$path) {
  $f=Get-Item -LiteralPath $path
  return [pscustomobject]@{ hash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant(); length=$f.Length; write_ticks=$f.LastWriteTimeUtc.Ticks }
}
$corpus=(Resolve-Path -LiteralPath $CorpusRoot).Path
$tempRoot=[IO.Path]::GetFullPath($env:RUNNER_TEMP).TrimEnd([IO.Path]::DirectorySeparatorChar)+'\'
$outputFull=[IO.Path]::GetFullPath($OutputPath)
if (-not $corpus.StartsWith($tempRoot,[StringComparison]::OrdinalIgnoreCase) -or -not $outputFull.StartsWith($tempRoot,[StringComparison]::OrdinalIgnoreCase)) { throw 'Corpus and receipt output must remain under RUNNER_TEMP' }
$component=(Resolve-Path -LiteralPath $ComponentDll).Path
$manifest=Get-Content -LiteralPath (Join-Path $corpus 'input_manifest.json') -Raw | ConvertFrom-Json
if ($MusicManifestSha) {
  if (-not $env:V3_PYTHON_EXE) { throw 'Verified Python required for music shard admission' }
  & $env:V3_PYTHON_EXE tools/score_smart_tempo_v3_music_shard.py validate --manifest (Join-Path $corpus 'input_manifest.json') --sha $MusicManifestSha
  if ($LASTEXITCODE -ne 0 -or $manifest.schema -cnotin @('smart_tempo_v3_music_shard_inputs_v1','smart_tempo_v3_music_shard_inputs_v2','smart_tempo_v3_music_shard_inputs_v3')) { throw 'Music shard manifest rejected' }
} else {
  if ($manifest.schema -cne 'smart_tempo_v3_native_inputs_v1' -or $manifest.fixture_count -ne 12 -or $manifest.fixtures.Count -ne 12) { throw 'Frozen input manifest incomplete' }
}
Assert-PE $component $spec[2]
$hostBase=Join-Path $env:RUNNER_TEMP (('v3-host-'+$Architecture)+$(if ($Variant -ceq 'legacy') { '-legacy' } else { '' }))
if ($MusicManifestSha) { $hostBase += ('-music-shard-{0:D2}' -f [int]$manifest.shard) }
if (Test-Path -LiteralPath $hostBase) { throw 'Isolated host directory not fresh' }
$installer=Join-Path $env:RUNNER_TEMP ('foobar-'+$Architecture+'.exe')
if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) { Invoke-WebRequest -Uri $spec[0] -OutFile $installer }
if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash -cne $spec[1]) { throw 'Official foobar installer hash mismatch' }
$install=Start-Process -FilePath $installer -ArgumentList @('/S',"/D=$hostBase") -Wait -PassThru
if ($install.ExitCode -ne 0) { throw 'Official foobar installation failed' }
$exe=Join-Path $hostBase 'foobar2000.exe'
Assert-PE $exe $spec[2]
$componentDir=Join-Path $hostBase 'components'
New-Item -ItemType Directory -Force -Path $componentDir | Out-Null
$componentCopy=Join-Path $componentDir 'foo_smart_tempo.dll'
Copy-Item -LiteralPath $component -Destination $componentCopy
$componentHash=(Get-FileHash -LiteralPath $component -Algorithm SHA256).Hash.ToLowerInvariant()
if ($componentHash -cne (Get-FileHash -LiteralPath $componentCopy -Algorithm SHA256).Hash.ToLowerInvariant()) { throw 'Native probe DLL copy hash mismatch' }
Write-Host ("SMART_TEMPO_NATIVE_DLL_SHA256={0};VARIANT={1};ARCH={2};ENGINE={3}" -f $componentHash,$Variant,$spec[3],$EngineSha)
New-Item -ItemType File -Path (Join-Path $hostBase 'portable_mode_enabled') -Force | Out-Null
$fixtures=[Collections.Generic.List[object]]::new()
foreach ($row in $manifest.fixtures) {
  $index=[int]$row.index
  $token=[Guid]::NewGuid().ToString('N').ToLowerInvariant()
  $fixtureRoot=Join-Path $env:RUNNER_TEMP ('smart-tempo-v3-'+$token)
  New-Item -ItemType Directory -Path $fixtureRoot | Out-Null
  $name=('fixture-{0:D3}.wav' -f $index)
  $target=Join-Path $fixtureRoot $name
  $source=Join-Path (Join-Path $corpus 'inputs') ([string]$row.file)
  Copy-Item -LiteralPath $source -Destination $target
  $before=Stamp $target
  if ($before.hash -cne ([string]$row.wav_sha256)) { throw "Fixture WAV hash mismatch at index $index" }
  $receipt=Join-Path $fixtureRoot ('receipt-{0:D3}.json' -f $index)
  $ready=$receipt+'.ready'
  $partial=$receipt+'.partial'
  $failed=$receipt+'.failed'
  $failedPartial=$failed+'.partial'
  if ((Test-Path $receipt) -or (Test-Path $ready) -or (Test-Path $partial) -or (Test-Path $failed) -or (Test-Path $failedPartial)) { throw 'Stale receipt object before case' }
  $oldProbe=$env:SMART_TEMPO_V3_PROBE
  $oldToken=$env:SMART_TEMPO_V3_TOKEN
  $oldIndex=$env:SMART_TEMPO_V3_INDEX
  $hadLegacy=Test-Path Env:SMART_TEMPO_CI_FIXTURE
  $oldLegacy=$env:SMART_TEMPO_CI_FIXTURE
  $proc=$null
  $resource=$null
  $timer=[Diagnostics.Stopwatch]::StartNew()
  try {
    $env:SMART_TEMPO_V3_PROBE='1'
    $env:SMART_TEMPO_V3_TOKEN=$token
    $env:SMART_TEMPO_V3_INDEX=[string]$index
    Remove-Item Env:SMART_TEMPO_CI_FIXTURE -ErrorAction SilentlyContinue
    $proc=Start-Process -FilePath $exe -PassThru
    $loadedUntil=[DateTime]::UtcNow.AddSeconds(40)
    $loaded=$false
    while ([DateTime]::UtcNow -lt $loadedUntil) {
      Start-Sleep -Milliseconds 500
      $proc.Refresh()
      if ($proc.HasExited) { throw 'foobar exited during v3 probe startup' }
      try { $loaded=@((Get-Process -Id $proc.Id).Modules | Where-Object ModuleName -EQ 'foo_smart_tempo.dll').Count -gt 0 } catch {}
      $quick=[V3HostUi]::Find($proc.Id,'Quick Appearance Setup')
      if ($quick -ne [IntPtr]::Zero) {
        if ([V3HostUi]::GetDlgItem($quick,1) -eq [IntPtr]::Zero) { throw 'Unrecognized first-run setup window' }
        [void][V3HostUi]::SendMessage($quick,0x111,[IntPtr]::new(1),[IntPtr]::Zero)
        Start-Sleep -Milliseconds 500
        if ([V3HostUi]::IsWindow($quick)) { throw 'Could not close identified first-run setup' }
      }
      if ($loaded) { break }
    }
    if (-not $loaded) { throw 'Isolated v3 probe component did not load in original host' }
    $quick=[V3HostUi]::Find($proc.Id,'Quick Appearance Setup')
    if ($quick -ne [IntPtr]::Zero) {
      if ([V3HostUi]::GetDlgItem($quick,1) -eq [IntPtr]::Zero) { throw 'Unrecognized first-run setup window' }
      [void][V3HostUi]::SendMessage($quick,0x111,[IntPtr]::new(1),[IntPtr]::Zero)
      Start-Sleep -Milliseconds 500
      if ([V3HostUi]::IsWindow($quick)) { throw 'Could not close identified first-run setup' }
    }
    New-Item -ItemType File -Path $ready -ErrorAction Stop | Out-Null
    $deadline=[DateTime]::UtcNow.AddSeconds(180)
    while ([DateTime]::UtcNow -lt $deadline) {
      $proc.Refresh()
      if ($proc.HasExited) { throw 'foobar exited before native receipt publication' }
      if (Test-Path -LiteralPath $failed) {
        $failureFile=Get-Item -LiteralPath $failed -Force
        if ($failureFile.PSIsContainer -or ($failureFile.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $failureFile.Length -le 0 -or $failureFile.Length -gt 64) { throw 'Invalid sanitized v3 host failure marker object' }
        $failureCode=Get-Content -LiteralPath $failed -Raw
        if ($failureCode -cnotin @('analysis_budget_exhausted','fixture_capture_failed','receipt_publication_failed','fixture_spec','fixture_lease_open','fixture_validate','lease_verify_initial','lease_verify_initial_complete','receipt_guard_before_canonicalize','lease_verify_before_canonicalize_complete','lease_verify_before_decoder_complete','receipt_guard_before_decoder','guarded_receipt_entry','admission_spec_validation','admission_initial_checkpoint','admission_header_read','admission_header_validation','admission_payload_read','admission_trailing_data_check','admission_digest_check','receipt_spec_validation','receipt_initial_checkpoint','receipt_channel_mask','receipt_contract_validation','receipt_rewind_before_admission','receipt_admission_before','receipt_admission_before_complete','receipt_capture_callback','receipt_capture_completed','receipt_snapshot','receipt_rewind_after_capture','receipt_admission_after','receipt_admission_after_complete','receipt_identity_check','receipt_fixture_stability_check','receipt_serialize','receipt_serialize_complete','receipt_final_source_verification','receipt_final_source_verified','lease_verify_before_canonicalize','lease_directory_identity','lease_directory_final_path','leased_file_identity','leased_file_final_path','reopen_leased_path','reopened_file_final_path','reopened_file_identity','reopened_file_identity_read','reopened_volume_compare','reopened_file_index_compare','reopened_file_size_compare','reopened_link_count_compare','reopened_directory_flag_compare','reopened_reparse_flag_compare','reopened_device_flag_compare','reopened_file_type_compare','reopened_device_attribute_compare','reopened_full_identity_guard','sdk_path_canonicalize','sdk_path_local_construct','sdk_path_local_provider','decoder_file_open','decoder_file_identity','sdk_path_admission','sdk_path_parse','sdk_path_compare','sdk_path_admission_complete','lease_verify_before_decoder','decoder_open','decoder_subsong_before','decoder_source_identity','decoder_initialize','pcm_capture','decoder_subsong_after','receipt_source_revalidation','legacy_carrier_admission','legacy_decoder_open','legacy_decoder_seek','legacy_decoder_pcm','legacy_decoder_finish','legacy_analyze','legacy_trace_capture')) { throw 'Invalid sanitized v3 host failure marker' }
        throw "Native v3 host probe failed at fixture index $index, sanitized stage: $failureCode"
      }
      if (Test-Path -LiteralPath $receipt -PathType Leaf) { break }
      Start-Sleep -Milliseconds 250
    }
    if (-not (Test-Path -LiteralPath $receipt -PathType Leaf)) { throw 'Timed out waiting for actual v3 host decode receipt' }
    $resource=Read-LiveHostResource $proc $timer
    Write-Host ("NATIVE_LIVE_RESOURCE_{0}_{1}_{2}=PASS" -f $Variant,$Architecture,$index)
  } finally {
    if ($proc -and -not $proc.HasExited) {
      [void]$proc.CloseMainWindow()
      if (-not $proc.WaitForExit(5000)) { $proc.Kill(); $proc.WaitForExit() }
    }
    $timer.Stop()
    if ($null -ne $oldProbe) { $env:SMART_TEMPO_V3_PROBE=$oldProbe } else { Remove-Item Env:SMART_TEMPO_V3_PROBE -ErrorAction SilentlyContinue }
    if ($null -ne $oldToken) { $env:SMART_TEMPO_V3_TOKEN=$oldToken } else { Remove-Item Env:SMART_TEMPO_V3_TOKEN -ErrorAction SilentlyContinue }
    if ($null -ne $oldIndex) { $env:SMART_TEMPO_V3_INDEX=$oldIndex } else { Remove-Item Env:SMART_TEMPO_V3_INDEX -ErrorAction SilentlyContinue }
    if ($hadLegacy) { $env:SMART_TEMPO_CI_FIXTURE=$oldLegacy }
    Remove-Item -LiteralPath $ready -ErrorAction SilentlyContinue
    # A failed or timed-out native run must still prove unchanged media.
    $after=Stamp $target
    if ($before.hash -cne $after.hash -or $before.length -ne $after.length -or $before.write_ticks -ne $after.write_ticks) { throw "No-write fixture identity changed at index $index" }
    Write-Host ("NATIVE_FIXTURE_IDENTITY_UNCHANGED_{0}_{1}_{2}=PASS" -f $Variant,$Architecture,$index)
  }
  if ((Test-Path -LiteralPath $partial) -or (Test-Path -LiteralPath $failedPartial) -or (Test-Path -LiteralPath $failed)) { throw "Atomic receipt left a partial or failure object at index $index" }
  $entries=@(Get-ChildItem -LiteralPath $fixtureRoot -Force)
  if (@($entries | Where-Object { $_.PSIsContainer -or ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) }).Count -ne 0) { throw "Unexpected directory/reparse output at index $index" }
  $names=@($entries | Select-Object -ExpandProperty Name | Sort-Object)
  $expectedNames=@($name,('receipt-{0:D3}.json' -f $index)) | Sort-Object
  if (Compare-Object $names $expectedNames) { throw "Unexpected file/metadata/CUE output in isolated fixture directory at index $index" }
  $result=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable
  if ($Variant -ceq 'v3' -and (-not $result.Contains('frontend_arm') -or $result['frontend_arm'] -cne 'R01_REFINED_CLOCK')) { throw 'Native v3 front-end arm mismatch' }
  if ($Variant -ceq 'legacy' -and $result.Contains('frontend_arm')) { throw 'Legacy comparator emitted V3 front-end arm' }
  if ($null -eq $resource) { throw 'Missing live native host resource observation' }
  $resource.decode_frames=[long]$result['decoded']
  $fixtures.Add(@{
    index=$index; case_id=[string]$row.case_id; source_path=$name
    wav_sha256=[string]$row.wav_sha256; pcm_sha256=[string]$row.pcm_sha256
    runtime=$resource
    result=$result
  })
  if ($Variant -ceq 'legacy') { Write-Host ("LEGACY_NATIVE_CASE_{0}_{1}=RECEIPT" -f $Architecture,$index) }
  else { Write-Host ("V3_NATIVE_CASE_{0}_{1}=RECEIPT" -f $Architecture,$index) }
}
$run=@{
 schema=$(if ($Variant -ceq 'legacy') { 'smart_tempo_v3_legacy_probe_run_v1' } else { 'smart_tempo_v3_probe_run_v1' })
 run_id=$(if ($Variant -ceq 'legacy') { "gha-{0}-{1}-{2}-legacy" -f $env:GITHUB_RUN_ID,$env:GITHUB_RUN_ATTEMPT,$spec[3] } else { "gha-{0}-{1}-{2}" -f $env:GITHUB_RUN_ID,$env:GITHUB_RUN_ATTEMPT,$spec[3] })
 engine_sha=$EngineSha
 architecture=$spec[3]
 variant=$Variant
 fixtures=@($fixtures)
}
$run | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $OutputPath -Encoding utf8
if ($Variant -ceq 'legacy') { Write-Host ("LEGACY_NATIVE_RUN={0};ARCH={1};CASES={2}" -f $run.run_id,$spec[3],$fixtures.Count) }
else { Write-Host ("V3_NATIVE_RUN={0};ARCH={1};CASES={2}" -f $run.run_id,$spec[3],$fixtures.Count) }

