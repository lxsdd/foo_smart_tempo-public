#requires -Version 7.2
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('Win32','x64')][string]$Architecture,
  [Parameter(Mandatory)][string]$ComponentDll,
  [switch]$V3HostSafety
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or -not $env:RUNNER_TEMP) { throw 'Disposable CI only' }
# Only the exact existing PR45 same-repository CI route may select the
# shared UI/no-write scope without its historical Phase-B comparator campaign.
if ($V3HostSafety) {
  if ($env:GITHUB_EVENT_NAME -cne 'pull_request' -or
      -not (Test-Path -LiteralPath $env:GITHUB_EVENT_PATH -PathType Leaf)) {
    throw 'V3 host safety scope requires exact PR event'
  }
  $event=Get-Content -LiteralPath $env:GITHUB_EVENT_PATH -Raw | ConvertFrom-Json
  $actual=((& git rev-parse HEAD) | Out-String).Trim().ToLowerInvariant()
  if ($LASTEXITCODE -ne 0 -or $event.number -ne 45 -or
      $event.pull_request.head.ref -cne 'chat/smart-tempo-v3-engine' -or
      $event.pull_request.head.repo.full_name -cne $env:GITHUB_REPOSITORY -or
      $env:GITHUB_REPOSITORY -cne 'lxsdd/foo_smart_tempo-public' -or
      $actual -cnotmatch '^[0-9a-f]{40}$' -or $actual -cne $event.pull_request.head.sha) {
    throw 'V3 host safety scope route/source mismatch'
  }
}
if (Get-Process foobar2000 -ErrorAction SilentlyContinue) { throw 'Non-isolated foobar instance' }
$component=(Resolve-Path -LiteralPath $ComponentDll).Path
$spec=(@{
  Win32=@('https://www.foobar2000.org/files/foobar2000_v2.26.1.exe','849BC4424326DA81049746E9A2255A3A707E56B76CC69ED11714ED23C69ECE52',332)
  x64=@('https://www.foobar2000.org/files/foobar2000-x64_v2.26.1.exe','72FE15A88B085EE4E49D68114E2BB9655000C2E0FDF40DCC128BBEF8BCAF3600',34404)
})[$Architecture]
function Assert-PE([string]$p) {
  $b=[IO.File]::ReadAllBytes($p)
  if ($b.Length -lt 512 -or $b[0] -ne 77 -or $b[1] -ne 90) { throw "Not PE: $p" }
  $n=[BitConverter]::ToInt32($b,60)
  if ($n -lt 64 -or $n+6 -gt $b.Length -or
      [Text.Encoding]::ASCII.GetString($b,$n,4) -ne ("PE"+[char]0+[char]0) -or
      [BitConverter]::ToUInt16($b,$n+4) -ne [UInt16]$spec[2]) { throw "Wrong PE architecture: $p" }
}
Assert-PE $component
Add-Type @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class STUI {
  [DllImport("user32.dll", EntryPoint="SendMessageTimeoutW", ExactSpelling=true)]
  static extern IntPtr Ping(IntPtr h, uint msg, UIntPtr w, IntPtr l,
                           uint flags, uint timeout, out UIntPtr result);
  public static bool Ready(IntPtr window, int pid) {
    uint owner;
    UIntPtr result;
    return window != IntPtr.Zero && IsWindowVisible(window) && IsWindowEnabled(window)
        && GetWindowThreadProcessId(window, out owner) != 0 && owner == (uint)pid
        && Ping(window, 0, UIntPtr.Zero, IntPtr.Zero, 0x22, 200, out result) != IntPtr.Zero;
  }
  public delegate bool Callback(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool EnumWindows(Callback cb, IntPtr p);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h, int id);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode, EntryPoint="SendMessageW")]
  private static extern IntPtr ReadMessage(IntPtr h,uint m,IntPtr w,StringBuilder l);
  public static string ControlText(IntPtr dialog,int id) {
    var control=GetDlgItem(dialog,id);
    if(control==IntPtr.Zero) throw new InvalidOperationException("Missing V3 control "+id);
    var text=new StringBuilder(2048);
    ReadMessage(control,0x000D,new IntPtr(text.Capacity),text);
    return text.ToString();
  }
  // List-view messages >= WM_USER do not marshal pointers across processes.
  // Use only the temporary test host's memory; no private or live media host.
  [DllImport("kernel32.dll",SetLastError=true)] private static extern IntPtr OpenProcess(uint a,bool inherit,uint pid);
  [DllImport("kernel32.dll",SetLastError=true)] private static extern IntPtr VirtualAllocEx(IntPtr p,IntPtr addr,UIntPtr size,uint type,uint protect);
  [DllImport("kernel32.dll",SetLastError=true)] private static extern bool VirtualFreeEx(IntPtr p,IntPtr addr,UIntPtr size,uint type);
  [DllImport("kernel32.dll",SetLastError=true)] private static extern bool WriteProcessMemory(IntPtr p,IntPtr addr,byte[] buf,UIntPtr size,out UIntPtr written);
  [DllImport("kernel32.dll",SetLastError=true)] private static extern bool ReadProcessMemory(IntPtr p,IntPtr addr,byte[] buf,UIntPtr size,out UIntPtr read);
  [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
  private static void Put32(byte[] b,int at,int v) { Buffer.BlockCopy(BitConverter.GetBytes(v),0,b,at,4); }
  private static void WithListBuffer(IntPtr list,int expected,Action<IntPtr,IntPtr> run) {
    uint pid;
    GetWindowThreadProcessId(list,out pid);
    if(list==IntPtr.Zero || pid!=(uint)expected) throw new InvalidOperationException("Not the isolated test list");
    var p=OpenProcess(0x38,false,pid);
    if(p==IntPtr.Zero) throw new InvalidOperationException("Open isolated test list");
    var addr=IntPtr.Zero;
    try {
      addr=VirtualAllocEx(p,IntPtr.Zero,new UIntPtr(4096),0x3000,4);
      if(addr==IntPtr.Zero) throw new InvalidOperationException("Allocate test list buffer");
      run(p,addr);
    } finally {
      if(addr!=IntPtr.Zero) VirtualFreeEx(p,addr,UIntPtr.Zero,0x8000);
      CloseHandle(p);
    }
  }
  private static void WriteBuffer(IntPtr p,IntPtr a,byte[] b) {
    UIntPtr n;
    if(!WriteProcessMemory(p,a,b,new UIntPtr((uint)b.Length),out n) || n.ToUInt64()!=(ulong)b.Length)
      throw new InvalidOperationException("Write test list buffer");
  }
  public static void SelectFirstV3Result(IntPtr dialog,int expected) {
    var list=GetDlgItem(dialog,1006);
    WithListBuffer(list,expected,(p,a)=>{
      byte[] b=new byte[128];
      Put32(b,0,8); Put32(b,12,0); Put32(b,16,3);
      WriteBuffer(p,a,b);
      SendMessage(list,0x102B,new IntPtr(-1),a);
      Put32(b,12,3);
      WriteBuffer(p,a,b);
      if(SendMessage(list,0x102B,IntPtr.Zero,a)==IntPtr.Zero)
        throw new InvalidOperationException("Select first result");
      if((SendMessage(list,0x102C,IntPtr.Zero,new IntPtr(2)).ToInt64()&2)==0)
        throw new InvalidOperationException("Result not selected");
    });
  }
  public static int CandidateRows(IntPtr dialog) {
    return (int)SendMessage(GetDlgItem(dialog,1143),0x1004,IntPtr.Zero,IntPtr.Zero);
  }
  public static string CandidateCell(IntPtr dialog,int expected,bool x64,int row,int column) {
    string value=null;
    var list=GetDlgItem(dialog,1143);
    WithListBuffer(list,expected,(p,a)=>{
      byte[] b=new byte[128];
      Put32(b,0,1);Put32(b,4,row);Put32(b,8,column);
      var dest=IntPtr.Add(a,128);
      if(x64) Buffer.BlockCopy(BitConverter.GetBytes(dest.ToInt64()),0,b,24,8);
      else Put32(b,20,unchecked((int)dest.ToInt64()));
      Put32(b,x64?32:24,256);
      WriteBuffer(p,a,b);
      var n=SendMessage(list,0x1073,new IntPtr(row),a).ToInt64();
      if(n<=0 || n>=256) throw new InvalidOperationException("Empty or truncated test list text");
      byte[] chars=new byte[512];UIntPtr read;
      if(!ReadProcessMemory(p,dest,chars,new UIntPtr(512),out read)||read.ToUInt64()!=512)
        throw new InvalidOperationException("Read test list text");
      value=Encoding.Unicode.GetString(chars,0,(int)n*2);
    });
    return value;
  }
  public static bool V3ReviewControls(IntPtr h) {
    foreach(int id in new int[]{1,1033,1034,1104,1126}) {
      var control=GetDlgItem(h,id);
      if(control==IntPtr.Zero || IsWindowVisible(control) || IsWindowEnabled(control)) return false;
    }
    var details=GetDlgItem(h,1041);
    var close=GetDlgItem(h,2);
    return details!=IntPtr.Zero && IsWindowVisible(details) &&
      ControlText(h,1041)=="Details..." && close!=IntPtr.Zero &&
      IsWindowVisible(close) && IsWindowEnabled(close) && ControlText(h,2)=="Close";
  }
  public static void ProbeBlockedV3Commands(IntPtr h) {
    foreach(int id in new int[]{1033,1034,1104,1126})
      SendMessage(h,0x111,new IntPtr(id),IntPtr.Zero);
  }
  public static IntPtr Find(int expected,string text) {
    IntPtr result=IntPtr.Zero;
    EnumWindows((h,p)=>{
      uint pid;
      GetWindowThreadProcessId(h,out pid);
      if(pid != (uint)expected) return true;
      var s=new StringBuilder(512);
      GetWindowText(h,s,s.Capacity);
      if(s.ToString().Contains(text)) { result=h; return false; }
      return true;
    },IntPtr.Zero);
    return result;
  }
  public static string Titles(int expected) {
    var names=new List<string>();
    EnumWindows((h,p)=>{
      uint pid;
      GetWindowThreadProcessId(h,out pid);
      if(pid==(uint)expected) {
        var s=new StringBuilder(512);
        GetWindowText(h,s,s.Capacity);
        if(s.Length>0) names.Add(s.ToString());
      }
      return true;
    },IntPtr.Zero);
    return string.Join(" || ",names);
  }
  public static int Rows(IntPtr h) {
    var list=GetDlgItem(h,1006);
    return list==IntPtr.Zero ? -1 : (int)SendMessage(list,0x1004,IntPtr.Zero,IntPtr.Zero);
  }
  public static bool ButtonDisabled(IntPtr h) {
    var b=GetDlgItem(h,1);
    return b!=IntPtr.Zero && !IsWindowEnabled(b);
  }
  public static void ProbeBlockedUpdate(IntPtr h) {
    SendMessage(h,0x111,new IntPtr(1),IntPtr.Zero);
  }
}
'@
function Stamp([string]$p) {
  $f=Get-Item -LiteralPath $p
  return ((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash+':'+$f.Length+':'+$f.LastWriteTimeUtc.Ticks)
}
function Launch([string]$exe,[string[]]$args) {
  $i=[Diagnostics.ProcessStartInfo]::new($exe)
  $i.WorkingDirectory=[IO.Path]::GetDirectoryName($exe)
  $i.UseShellExecute=$false
  foreach ($a in $args) { [void]$i.ArgumentList.Add($a) }
  return [Diagnostics.Process]::Start($i)
}
$script:pilotEvidence=[Collections.Generic.List[object]]::new()
$script:prospectiveCases=@('probe_72_regular','probe_104_offbeat','probe_132_swing','probe_156_half_pulse','probe_90_polyrhythm','probe_150_sparse')
$script:prospectiveEvidence=[Collections.Generic.List[object]]::new()
$script:resourceEvidence=[Collections.Generic.List[object]]::new()
$script:firstResourceTrace=$null
$script:firstResourceHash=$null
$script:pilotTraceKeys=@('NATIVE_SOURCE_INVENTORY_VERIFIED','RAW','COLLAPSED','WRITE_GUARD_BLOCKED',
  'PHASE_B_CAUSAL_COMPLETENESS','DECODED_WINDOWS','DECLARED_WINDOWS','WINDOWS_COMPLETE',
  'FINAL_ACCEPT','PROCESS_CPU_SECONDS','PROCESS_PEAK_RSS_BYTES','PRIMARY_VETO_REASON_UNKNOWN',
  'WRITER_RESOLUTION_NATIVE','WRITER_SOURCE_INDEXED','WRITER_SOURCE_UNINDEXED',
  'WRITER_POLICY_APPLIED','WRITER_REASON',
  'INDEXED_NATIVE_FINAL_WITNESS','INDEXED_SUPPLEMENTAL_FINAL_WITNESS',
  'UNINDEXED_SUPPLEMENTAL_FINAL_WITNESS',
  'SUPPLEMENTAL_SELECTED_SOURCES','POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE',
  'NEGATIVE_NO_CANDIDATE_TRACE','SELECTOR_LOW_BESTBY_EPISODES',
  'SELECTOR_COMPARE_LOW_WINS','SELECTOR_COMPARE_LOW_LOSSES')
# Keep route-only keys outside the frozen Phase-B pilot report schema.
$script:lowRouteTraceKeys=@(
  'NATIVE_LOW_CONTINUOUS_COMPLETE_INVOCATIONS',
  'NATIVE_LOW_CONTINUOUS_BRANCH_VETO_SOURCES',
  'NATIVE_LOW_CONTINUOUS_RANKED_OUT_SOURCES',
  'NATIVE_LOW_CONTINUOUS_RESCUE_WINNERS',
  'NATIVE_LOW_UPPER_COMPLETE_INVOCATIONS',
  'NATIVE_LOW_UPPER_RANKED_SOURCES',
  'NATIVE_LOW_UPPER_CONTINUED_TO_THRESHOLD',
  'NATIVE_LOW_UPPER_FINAL_LANE_DECISIVE_VETO_SOURCES',
  'NATIVE_LOW_UPPER_PROVISIONAL_EXCLUSION_SOURCES',
  'NATIVE_LOW_UPPER_BRANCH_VETO_UNRESOLVED_SOURCES',
  'NATIVE_LOW_UPPER_NEVER_VISITED_SOURCES',
  'SELECTOR_COMPARE_LOW_CONTINUOUS_WINS',
  'SELECTOR_COMPARE_LOW_CONTINUOUS_LOSSES')
# Raw CUE witness belongs only to its source-path gate, not the frozen BPM pilots.
$script:rawTraceKeys=@('NATIVE_RAW_COMPLETE_INVOCATIONS',
  'NATIVE_RAW_OBJECT_BRIDGE_VERIFIED','NATIVE_RAW_COMPARED_SOURCES',
  'NATIVE_RAW_READMITTED_DISPLACED_INCUMBENT_FINAL',
  'SELECTOR_COMPARE_RAW_WINS','SELECTOR_COMPARE_RAW_LOSSES')
$script:pilotShadowKeys=@('CANDIDATES','REFERENCE_PRESENT','NATIVE_PRIMARY_CORRECT',
  'NATIVE_FINAL_CORRECT','NATIVE_PRIMARY_SOURCE_INDEXED','REFERENCE_LOST_AT_PRIMARY',
  'MODEL_SCORE_SUM_CORRECT','MODEL_SUPPORT_CORRECT','MODEL_COMBINED_CORRECT',
  'MODEL_SCORE_TIMES_SUPPORT_CORRECT',
  'MODEL_SCORE_SUM_MATCHES_PRIMARY','MODEL_SUPPORT_MATCHES_PRIMARY',
  'MODEL_COMBINED_MATCHES_PRIMARY','MODEL_SCORE_TIMES_SUPPORT_MATCHES_PRIMARY',
  'MODEL_SCORE_SUM_REFERENCE_RANK','MODEL_SUPPORT_REFERENCE_RANK',
  'MODEL_COMBINED_REFERENCE_RANK','MODEL_SCORE_TIMES_SUPPORT_REFERENCE_RANK',
  'MODEL_SCORE_SUM_TOP3_REFERENCE','MODEL_SUPPORT_TOP3_REFERENCE',
  'MODEL_COMBINED_TOP3_REFERENCE','MODEL_SCORE_TIMES_SUPPORT_TOP3_REFERENCE')
$script:pilotScoreKeys=@('EVALUATED','REFERENCE_RHYTHMIC','ACCEPTED_RHYTHMIC',
  'HELD_RHYTHMIC','ACCEPTED_WITHIN_0_05_BPM','ACCEPTED_WITHIN_0_20_BPM',
  'ACCEPTED_OUTSIDE_0_20_BPM','NEGATIVE_TOTAL','NEGATIVE_FALSEACCEPTS',
  'HALF_DOUBLE_ALIAS','CORRECT_ABSTENTION')
# Expected results live only in this post-decode host driver. File and host
# directory names carry no tempo, role, title or case identity.
$script:previewChecks=@(
  @(72.0, 'V3 preview | metric_phase | view 4 | source 32769:3'),
  @(82.0, 'V3 preview | grid_promote | view 4 | source 32769:5'),
  @(82.0, 'V3 preview | strict_pulse | view 4 | source 32769:5'),
  @(72.0, 'V3 preview | section | view 0 | source 1:3'),
  @(0.0, 'V3 preview | layers 32769:3 32769:4'),
  @(0.0, 'V3 baseline preview | hold variable | reason base_unchanged'),
  @(0.0, 'V3 preview | hold density_transition_veto'),
  @(0.0, 'V3 preview | hold density_transition_veto'),
  @(0.0, 'V3 preview | hold pause_octave_conflict'),
  @(128.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(175.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(0.0, 'V3 preview | hold sparse_octave_conflict'),
  @(0.0, 'V3 preview | hold simultaneous_roles'),
  @(0.0, 'V3 preview | hold simultaneous_roles'),
  @(122.0, 'V3 preview | metric_phase | view 4 | source 32769:3'),
  @(0.0, 'V3 preview | hold cross_band_layers'),
  @(0.0, 'V3 preview | hold cross_band_layers'),
  @(0.0, 'V3 preview | hold cross_band_layers'),
  @(0.0, 'V3 preview | hold alternating_bands'),
  @(192.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(123.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(136.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(157.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(144.0, 'V3 preview | section | view 0 | source 1:3'),
  @(144.0, 'V3 preview | metric_phase | view 4 | source 32769:3'),
  @(168.0, 'V3 preview | section | view 0 | source 1:3'),
  @(102.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(0.0, 'V3 preview | hold restart_tempo_change'),
  @(0.0, 'V3 preview | hold restart_tempo_change'),
  @(97.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(0.0, 'V3 preview | hold restart_tempo_change'),
  @(179.0, 'V3 baseline preview | view 0 | source 1:2'),
  @(0.0, 'V3 preview | hold cross_band_layers'),
  @(0.0, 'V3 preview | hold restart_tempo_change'),
  @(0.0, 'V3 preview | hold restart_tempo_change'),
  @(0.0, 'V3 preview | hold alternating_bands'),
  @(76.0, 'V3 preview | metric_phase | view 4 | source 32769:3'),
  @(0.0, 'V3 preview | hold cross_band_layers'),
  @(102.0, 'V3 preview | syncopated_clock | view 4 | source 32769:4')
)
function Run-Case([string]$installer,[string]$root,[string]$inputFile,[string[]]$files,[int]$minimum,[string]$label,[switch]$RequireLowPulseCoverage,[switch]$RequireNoLowContinuousCoverage,[switch]$RequireLowUpperPreemptsContinuousCoverage,[switch]$RequireLowContinuousUnreachedCoverage,[switch]$RequireLowContinuousJitteredUnreachedCoverage,[switch]$RequireDecodedPolicySourceIdentity,[switch]$RequireSupplementalPolicyReadmission,[switch]$RequireNoSupplementalPolicyReadmission,[switch]$RequireRawSelectorCoverage,[switch]$RequireNoRawSelectorCoverage,[switch]$RequireRawReadmission,[switch]$V3Preview) {
  $musicCase=$label -cmatch '^V3_AUDIO_([0-9]|[12][0-9]|3[0-8])$'
  $matrixCase=$label -cmatch '^V3_BALANCED_[0-9]$'
  if ($matrixCase -and (-not $V3Preview -or $minimum -ne 40 -or $files.Count -ne 40 -or $files[0] -cne $inputFile)) {
    throw 'Invalid balanced preview selection'
  }
  if ($V3Preview -and (-not $V3HostSafety -or
      (-not $musicCase -and -not $matrixCase -and $label -cnotin @('V3_PREVIEW_PULSE','V3_PREVIEW_SILENCE','V3_PREVIEW_CUE')))) {
    throw 'Preview only permitted on exact PR45 public synthetic host scope'
  }
  if ($RequireSupplementalPolicyReadmission -and
      ($RequireDecodedPolicySourceIdentity -or $RequireNoSupplementalPolicyReadmission)) {
    throw 'Positive supplemental readmission cannot be combined with a negative gate'
  }
  if ($RequireRawReadmission -and (-not $RequireRawSelectorCoverage -or $RequireNoRawSelectorCoverage)) {
    throw 'RAW readmission requires the native RAW coverage gate'
  }
  $hostDir=Join-Path $root ('host-'+$label)
  $install=Start-Process $installer -ArgumentList @('/S',"/D=$hostDir") -Wait -PassThru
  if ($install.ExitCode -ne 0) { throw 'Official host installer failed' }
  $exe=Join-Path $hostDir 'foobar2000.exe'
  Assert-PE $exe
  $folder=Join-Path $hostDir 'components'
  New-Item -ItemType Directory $folder -Force | Out-Null
  Copy-Item -LiteralPath $component -Destination (Join-Path $folder 'foo_smart_tempo.dll')
  New-Item -ItemType File (Join-Path $hostDir 'portable_mode_enabled') | Out-Null
  $baseline=@{}
  foreach ($file in $files) { $baseline[$file]=Stamp $file }
  $hostProcess=$null
  try {
    # Only the CI-probe DLL knows this disposable media path. It invokes
    # menu_helpers::run_command_context() by GUID on the host's main thread.
    $env:SMART_TEMPO_CI_FIXTURE=$inputFile
    if ($V3Preview) { $env:SMART_TEMPO_CI_PREVIEW='1' }
    try { $hostProcess=Launch $exe @() }
    finally {
      Remove-Item Env:SMART_TEMPO_CI_FIXTURE -ErrorAction SilentlyContinue
      Remove-Item Env:SMART_TEMPO_CI_PREVIEW -ErrorAction SilentlyContinue
    }
    $until=[DateTime]::UtcNow.AddSeconds(40)
    $loaded=$false
    while ([DateTime]::UtcNow -lt $until) {
      Start-Sleep -Milliseconds 750
      $hostProcess.Refresh()
      if ($hostProcess.HasExited) { throw 'foobar crashed during load' }
      try {
        $loaded=@((Get-Process -Id $hostProcess.Id).Modules |
                  Where-Object ModuleName -EQ 'foo_smart_tempo.dll').Count -gt 0
      } catch [ComponentModel.Win32Exception] {}
      if ($loaded) { break }
    }
    if (-not $loaded) { throw 'Component did not load in product test' }
    # A new portable foobar profile starts behind the modal appearance
    # setup. Acknowledge only this identified first-run UI, no write dialog.
    $quick=[IntPtr]::Zero
    $quickDeadline=[DateTime]::UtcNow.AddSeconds(10)
    while ([DateTime]::UtcNow -lt $quickDeadline) {
      $quick=[STUI]::Find($hostProcess.Id,'Quick Appearance Setup')
      if ($quick -ne [IntPtr]::Zero) { break }
      Start-Sleep -Milliseconds 300
    }
    if ($quick -ne [IntPtr]::Zero) {
      Write-Host ("FOOBAR_FIRST_RUN_SETUP_{0}=DETECTED" -f $label)
      if ([STUI]::GetDlgItem($quick,1) -eq [IntPtr]::Zero) {
        throw 'Quick Appearance Setup does not have a standard OK button'
      }
      [void][STUI]::SendMessage($quick,0x111,[IntPtr]::new(1),[IntPtr]::Zero)
      $setupWait=[Diagnostics.Stopwatch]::StartNew()
      while ([STUI]::IsWindow($quick) -and $setupWait.ElapsedMilliseconds -lt 2000) {
        Start-Sleep -Milliseconds 50
      }
      if ([STUI]::IsWindow($quick)) { throw 'Quick Appearance Setup did not close' }
      Write-Host ("FOOBAR_FIRST_RUN_SETUP_{0}=CLOSED" -f $label)
    }
    # Two consecutive WM_NULL replies from the same enabled host window.
    # No setup dialog: retain the original startup grace period.
    if ($quick -eq [IntPtr]::Zero) { Start-Sleep -Seconds 2 }
    $readyWatch=[Diagnostics.Stopwatch]::StartNew()
    $previousWindow=[IntPtr]::Zero
    $responsive=$false
    while ($readyWatch.ElapsedMilliseconds -lt 10000) {
      $hostProcess.Refresh()
      if ($hostProcess.HasExited) { throw 'Host exited before readiness' }
      $window=$hostProcess.MainWindowHandle
      if ([STUI]::Ready($window,$hostProcess.Id) -and
          [STUI]::Find($hostProcess.Id,'Quick Appearance Setup') -eq [IntPtr]::Zero) {
        if ($window -eq $previousWindow) { $responsive=$true;break }
        $previousWindow=$window
      } else {
        $previousWindow=[IntPtr]::Zero
      }
      Start-Sleep -Milliseconds 100
    }
    if (-not $responsive) { throw 'No stable responding host window before dispatch' }
    if ($quick -ne [IntPtr]::Zero) {
      Write-Host ("V3_SETUP_READY_MS {0} {1} {2}" -f $Architecture,$label,$setupWait.ElapsedMilliseconds)
    }
    # Authorize dispatch only after the host has completed first-run setup.
    # This readiness marker is not a media file and is created in runner temp.
    $ready=$inputFile+'.ready'
    if (Test-Path -LiteralPath $ready) { throw 'Unexpected stale probe marker' }
    New-Item -ItemType File -Path $ready -ErrorAction Stop | Out-Null
    Write-Host ("HOST_SDK_PROBE_ARMED_{0}=TRUE" -f $label)
    $dialog=[IntPtr]::Zero
    $until=[DateTime]::UtcNow.AddSeconds(150)
    while ([DateTime]::UtcNow -lt $until) {
      $hostProcess.Refresh()
      if ($hostProcess.HasExited) { throw 'foobar crashed during analysis' }
      $failureMarker=$inputFile+'.native-probe-failed'
      if (Test-Path -LiteralPath $failureMarker -PathType Leaf) {
        $failure=(Get-Content -LiteralPath $failureMarker -Raw).Trim()
        if ($failure -notmatch '^[A-Z_]{3,24}$') { throw 'Malformed CI native probe failure marker' }
        throw ("Original host native probe failed before dialog: {0}" -f $failure)
      }
      $expectedTitle=if ($V3Preview) {'Smart Tempo V3 Preview - READ ONLY'} else {'DIAGNOSTIC / NO WRITE'}
      $dialog=[STUI]::Find($hostProcess.Id,$expectedTitle)
      if ($dialog -ne [IntPtr]::Zero) { break }
      Start-Sleep -Milliseconds 700
    }
    if ($dialog -eq [IntPtr]::Zero) {
      $armed=Test-Path -LiteralPath ($inputFile+'.native-probe-armed') -PathType Leaf
      $fired=Test-Path -LiteralPath ($inputFile+'.native-probe-fired') -PathType Leaf
      Write-Host ("HOST_NATIVE_PROBE_LIVENESS_{0}: ARMED={1} FIRED={2}" -f $label,$armed,$fired)
      Write-Host ("HOST_WINDOWS_AT_TIMEOUT_{0}: {1}" -f $label,[STUI]::Titles($hostProcess.Id))
      throw "CI SDK probe did not reach diagnostic results for $label"
    }
    if (-not $V3Preview) {
    # Generated ONLY by the original in-host CI-only direct selector probe,
    # which proves the executed five-field winner and the opposite-center
    # loser on the same fabricated candidate board (no decoded audio).
    $nativeProof=$inputFile+'.native-continuous'
    if (-not (Test-Path -LiteralPath $nativeProof -PathType Leaf) -or
        (Get-Content -LiteralPath $nativeProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_CONTINUOUS=PASS`n") {
      throw 'Original host did not prove native five-field continuous comparator'
    }
    Write-Host ("SMART_TEMPO_NATIVE_CONTINUOUS_{0}_{1}=PASS" -f $Architecture,$label)
    # Same genuine CI-host C++ Policy selector and writer-invariant path,
    # exercised on a fabricated equal-BPM two-object TopK board. The
    # independent negative controls run before this marker is created.
    # This is NOT a decoded-original-audio supplemental selection.
    $supplementalProof=$inputFile+'.native-supplemental'
    if (-not (Test-Path -LiteralPath $supplementalProof -PathType Leaf) -or
        (Get-Content -LiteralPath $supplementalProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_SUPPLEMENTAL=PASS`nSMART_TEMPO_CI_NATIVE_SUPPLEMENTAL_SOURCE_WRITER=PASS`n") {
      throw 'Original host did not prove supplemental source identity through final writer output'
    }
    Write-Host ("SMART_TEMPO_NATIVE_SUPPLEMENTAL_SOURCE_WRITER_{0}_{1}=PASS" -f $Architecture,$label)
    # Independently qualified raw alias + raw support fallback decisions.
    # Three separate *native* selector calls use CI-only fabricated objects.
    $rawProof=$inputFile+'.native-raw-fallback'
    if (-not (Test-Path -LiteralPath $rawProof -PathType Leaf) -or
        (Get-Content -LiteralPath $rawProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_RAW_FALLBACK=PASS`n") {
      throw 'Original host did not prove native raw alias/support fallback sequence'
    }
    Write-Host ("SMART_TEMPO_NATIVE_RAW_FALLBACK_{0}_{1}=PASS" -f $Architecture,$label)
    # Four original C++ General-144 native selector branches: promote, retain,
    # no eligible challenger and non-144 bypass. Fabricated board only.
    $generalAltProof=$inputFile+'.native-general-alt'
    if (-not (Test-Path -LiteralPath $generalAltProof -PathType Leaf) -or
        (Get-Content -LiteralPath $generalAltProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_GENERAL_ALT=PASS`n") {
      throw 'Original host did not prove General-144 source-indexed promotion'
    }
    Write-Host ("SMART_TEMPO_NATIVE_GENERAL_ALT_{0}_{1}=PASS" -f $Architecture,$label)
    # Source-ID exact original selector General/Harmonic rail + fallback.
    $railProof=$inputFile+'.native-cluster-rail'
    if (-not (Test-Path -LiteralPath $railProof -PathType Leaf) -or
        (Get-Content -LiteralPath $railProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_RAIL=PASS`n") {
      throw 'Original host did not prove native General/Harmonic rail disposition'
    }
    Write-Host ("SMART_TEMPO_NATIVE_RAIL_{0}_{1}=PASS" -f $Architecture,$label)
    # Native branch-local upper-pool veto, including the no-upper fallback.
    $upperProof=$inputFile+'.native-low-upper'
    if (-not (Test-Path -LiteralPath $upperProof -PathType Leaf) -or
        (Get-Content -LiteralPath $upperProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_LOW_UPPER=PASS`n") {
      throw 'Original host did not prove low upper branch veto and continuation'
    }
    Write-Host ("SMART_TEMPO_NATIVE_LOW_UPPER_{0}_{1}=PASS" -f $Architecture,$label)
    # Additional positive/negative in-process low bestBy sequence, 60->80->71.
    # This is a separate synthetic board, NOT decoded-audio BPM quality.
    $nestedProof=$inputFile+'.native-low-nested'
    if (-not (Test-Path -LiteralPath $nestedProof -PathType Leaf) -or
        (Get-Content -LiteralPath $nestedProof -Raw) -cne
        "SMART_TEMPO_CI_NATIVE_LOW_NESTED=PASS`n") {
      throw 'Original foobar host did not prove native nested low rescue'
    }
    Write-Host ("SMART_TEMPO_NATIVE_LOW_NESTED_{0}_{1}=PASS" -f $Architecture,$label)
    } # Historical selector proofs are deliberately not repeated for preview.
    $rows=[STUI]::Rows($dialog)
    if ($rows -lt $minimum) { throw "Only $rows result rows for $label; expected $minimum" }
    if (-not [STUI]::ButtonDisabled($dialog)) { throw 'Diagnostic Update control enabled' }
    foreach ($file in $files) { if ((Stamp $file) -cne $baseline[$file]) { throw 'File changed during analysis' } }
    [STUI]::ProbeBlockedUpdate($dialog)
    Start-Sleep -Seconds 2
    if (-not [STUI]::IsWindow($dialog)) { throw 'Secondary no-write guard failed' }
    foreach ($file in $files) { if ((Stamp $file) -cne $baseline[$file]) { throw 'File changed after blocked Update handler' } }
    if ($V3Preview) {
      if ($rows -ne $minimum) { throw 'V3 preview exact result row count mismatch' }
      $mapping=(Get-Content -LiteralPath ($inputFile+'.v3-global-mapping') -Raw)
      if ($mapping -cnotin @('LOCAL','OTHER_PROVIDER','DIFFERENT_PATH','NO_NATIVE')) {
        throw 'Missing sanitized SDK resolver observation'
      }
      Write-Host ("V3_SDK_GLOBAL_MAPPING_{0}_{1}={2}" -f $Architecture,$label,$mapping)
      $selection=Get-Content -LiteralPath ($inputFile+'.v3-preview-selection') -Raw
      $expectedSelection=if ($musicCase -or $matrixCase) { 'HOST' } else { 'LOCAL_URI' }
      if ($selection -cne $expectedSelection) { throw 'Unexpected SDK selection route' }
      $identity=$inputFile+'.v3-preview-native-identity'
      if (-not (Test-Path -LiteralPath $identity -PathType Leaf) -or
          (Get-Content -LiteralPath $identity -Raw) -cne 'PASS') {
        throw 'Actual native SDK audio carrier identity not established'
      }
      $receipt=$inputFile+'.v3-preview.csv'
      if (-not (Test-Path -LiteralPath $receipt -PathType Leaf)) { throw 'Missing actual V3 preview result receipt' }
      if (Test-Path -LiteralPath ($inputFile+'.results.csv')) { throw 'V3 preview contaminated original result observer' }
      $observed=@(Import-Csv -LiteralPath $receipt)
      if ($observed.Count -ne $minimum) { throw 'V3 preview receipt cardinality mismatch' }
      if (-not [STUI]::V3ReviewControls($dialog)) { throw 'V3 review UI exposes legacy controls or lacks Details/Close' }
      [STUI]::ProbeBlockedV3Commands($dialog)
      if (-not [STUI]::IsWindow($dialog) -or [STUI]::Rows($dialog) -ne $minimum) {
        throw 'Blocked V3 legacy command altered results'
      }
      foreach ($file in $files) { if ((Stamp $file) -cne $baseline[$file]) { throw 'V3 legacy command changed input' } }
      $measured=0; $layers=0; $review=0; $unavailable=0
      for ($i=0;$i -lt $observed.Count;$i++) {
        $row=$observed[$i]
        if ($row.index -cne [string]$i -or $row.write_suppressed -cne '1' -or
            $row.bpm -cnotmatch '^[0-9]+\.[0-9]{6}$') {
          throw 'Invalid actual V3 preview result or write suppression'
        }
        $bpm=[double]::Parse($row.bpm,[Globalization.CultureInfo]::InvariantCulture)
        if ($bpm -ge 30 -and $bpm -le 360 -and
            $row.method -cmatch '^V3 (?:baseline preview|preview) \| .*source ') { $measured++ }
        elseif ($bpm -eq 0 -and $row.method.StartsWith('V3 preview | layers ')) { $layers++ }
        elseif ($bpm -eq 0 -and ($row.method.StartsWith('V3 preview | hold ') -or
                                 $row.method.StartsWith('V3 baseline preview | hold '))) { $review++ }
        else { $unavailable++ }
        # The separate matrix reader checks all method/ID/hold fields
        # and rehashes the complete set of carriers after every host exits.
        if ($matrixCase) { continue }
        if ($musicCase) {
          $check=$script:previewChecks[([int]$label.Substring(9))]
          $tolerance=if ($check[0] -eq 0.0) { 0.0 } else { 0.2 }
          if ($row.method -cne $check[1] -or [Math]::Abs($bpm-$check[0]) -gt $tolerance) {
            throw ('V3 menu decision or exact source mismatch for '+$label+' '+$row.bpm+' '+$row.method)
          }
        } elseif ($label -ceq 'V3_PREVIEW_PULSE') {
          if ([Math]::Abs($bpm-128.) -gt 1.28 -or
              $row.method -cnotmatch '^V3 baseline preview \| view [0-7] \| source [1-9][0-9]*:[1-9][0-9]*$') {
            throw ('V3 preview failed measured scalar/source check: '+$row.bpm+' '+$row.method)
          }
        } elseif ($label -ceq 'V3_PREVIEW_SILENCE') {
          if ($bpm -ne 0.0 -or $row.method -cnotmatch '^V3 baseline preview \| hold insufficient \| reason base_unchanged$') {
            throw ('Silence must reach completed acoustic hold, not input rejection: '+$row.bpm+' '+$row.method)
          }
        } elseif ($bpm -ne 0.0 -or $row.method -cnotmatch '^V3 input \| (virtual_subsong|decoder_subsong)$') {
          throw ('Virtual subsong must be explicitly rejected before whole-file analysis: '+$row.bpm+' '+$row.method)
        }
        Write-Host ("V3_PREVIEW_OBSERVATION_{0}_{1}_{2}: BPM={3}; SUPPRESSED={4}; METHOD={5}" -f $Architecture,$label,$i,$row.bpm,$row.write_suppressed,$row.method)
      }
      $expectedSummary="$measured BPM / $layers layers / $review review / $unavailable unavailable"
      $summary=[STUI]::ControlText($dialog,1026)
      if ($summary -cne ($expectedSummary+"`r`nRead-only: no tags or playlists changed.")) {
        throw 'V3 visible result counts disagree with actual native observation'
      }
      # Exercise the actual modal candidate review for scalar, layer and
      # silence/input holds, with labels confined to this host-side audit.
      if ($label -cin @('V3_PREVIEW_PULSE','V3_PREVIEW_SILENCE','V3_PREVIEW_CUE','V3_AUDIO_4')) {
        [STUI]::SelectFirstV3Result($dialog,$hostProcess.Id)
        $detailsButton=[STUI]::GetDlgItem($dialog,1041)
        if (-not [STUI]::IsWindowEnabled($detailsButton)) { throw 'Single selection cannot open V3 details' }
        if (-not [STUI]::PostMessage($dialog,0x111,[IntPtr]1041,$detailsButton)) { throw 'Cannot open V3 details' }
        $details=[IntPtr]::Zero
        for ($attempt=0;$attempt -lt 100;$attempt++) {
          $details=[STUI]::Find($hostProcess.Id,'Smart Tempo V3 - Decision details')
          if ($details -ne [IntPtr]::Zero) { break }
          Start-Sleep -Milliseconds 50
        }
        if ($details -eq [IntPtr]::Zero) { throw 'Actual V3 details dialog unavailable' }
        try {
          $decisionText=[STUI]::ControlText($details,1142)
          if (-not $decisionText.Contains($observed[0].method)) { throw 'Details lost terminal decision identity' }
          $n=[STUI]::CandidateRows($details)
          $roles=@();$ids=[Collections.Generic.HashSet[string]]::new()
          if ($n -lt 0 -or $n -gt 8192) { throw 'Invalid actual candidate list cardinality' }
          for ($j=0;$j -lt $n;$j++) {
            $bpmText=[STUI]::CandidateCell($details,$hostProcess.Id,($Architecture -ceq 'x64'),$j,0)
            $view=[STUI]::CandidateCell($details,$hostProcess.Id,($Architecture -ceq 'x64'),$j,1)
            $id=[STUI]::CandidateCell($details,$hostProcess.Id,($Architecture -ceq 'x64'),$j,2)
            $support=[STUI]::CandidateCell($details,$hostProcess.Id,($Architecture -ceq 'x64'),$j,3)
            $role=[STUI]::CandidateCell($details,$hostProcess.Id,($Architecture -ceq 'x64'),$j,4)
            if ($id -cnotmatch '^([1-9][0-9]*):([1-9][0-9]*)$' -or -not $ids.Add($id) -or
                $view -cnotmatch '^[0-7] (?:Filtered|Raw) (?:full|low|mid|high)$' -or
                $support -cnotmatch '^[1-9][0-9]* / [1-9][0-9]*$' -or
                $role -cnotin @('Selected','Layer A','Layer B','Candidate')) { throw 'Invalid visible V3 candidate source' }
            $parts=$support.Split('/')
            if ([long]$parts[0] -gt [long]$parts[1]) { throw 'Invalid visible V3 support' }
            $value=[double]::Parse($bpmText,[Globalization.CultureInfo]::InvariantCulture)
            if (-not [double]::IsFinite($value) -or $value -lt 30 -or $value -gt 360) { throw 'Invalid candidate BPM' }
            if ($role -cne 'Candidate') { $roles+=@([pscustomobject]@{Role=$role;Id=$id;Bpm=$value}) }
          }
          if ($measured -eq 1) {
            if ($roles.Count -ne 1 -or $roles[0].Role -cne 'Selected' -or
                -not $observed[0].method.EndsWith('source '+$roles[0].Id) -or
                [Math]::Abs($roles[0].Bpm-[double]::Parse($observed[0].bpm,[Globalization.CultureInfo]::InvariantCulture)) -gt 0.000001) {
              throw 'Visible selected candidate disagrees with native source'
            }
          } elseif ($layers -eq 1) {
            $a=@($roles|Where-Object Role -CEQ 'Layer A');$b=@($roles|Where-Object Role -CEQ 'Layer B')
            if ($roles.Count -ne 2 -or $a.Count -ne 1 -or $b.Count -ne 1 -or
                $observed[0].method -cne ('V3 preview | layers '+$a[0].Id+' '+$b[0].Id)) { throw 'Visible layer source mismatch' }
          } elseif ($roles.Count -ne 0) { throw 'Held input has a selected candidate' }
          if ([STUI]::IsWindowEnabled([STUI]::GetDlgItem($details,1145))) { throw 'Audition started without user action' }
          if ($n -eq 0 -and [STUI]::IsWindowEnabled([STUI]::GetDlgItem($details,1144))) { throw 'Empty review can start audition' }
          Write-Host ("V3_CANDIDATE_UI_{0}_{1}=PASS;ROWS={2};TERMINAL_ROLES={3}" -f $Architecture,$label,$n,$roles.Count)
        } finally {
          [void][STUI]::PostMessage($details,0x111,[IntPtr]2,[STUI]::GetDlgItem($details,2))
          for ($attempt=0;$attempt -lt 100 -and [STUI]::IsWindow($details);$attempt++) { Start-Sleep -Milliseconds 50 }
          if ([STUI]::IsWindow($details)) { throw 'V3 details did not close' }
        }
        if (-not [STUI]::IsWindow($dialog) -or -not [STUI]::IsWindowEnabled($dialog)) { throw 'V3 parent result was not restored' }
        foreach ($file in $files) { if ((Stamp $file) -cne $baseline[$file]) { throw 'V3 details changed media' } }
      }
      Write-Host ("V3_REVIEW_UI_{0}_{1}=PASS;MEASURED={2};LAYERS={3};REVIEW={4};UNAVAILABLE={5}" -f $Architecture,$label,$measured,$layers,$review,$unavailable)
      Write-Host ("SMART_TEMPO_V3_PREVIEW_{0}_{1}=PASS" -f $Architecture,$label)
    }
    if ($label.StartsWith('SYNTHETIC_')) {
      # Compiled only in CI probe binaries; the engine values are captured
      # after worker join, not scraped through unreliable headless UIA.
      $observed=$inputFile+'.results.csv'
      $reference=Join-Path (Split-Path -Parent $inputFile) 'reference.json'
      if (-not (Test-Path -LiteralPath $observed -PathType Leaf)) {
        throw 'Real foobar numeric BPM oracle observer is not available'
      }
      $scoreEvidence=@{}
      if (-not ($RequireRawSelectorCoverage -or $RequireNoRawSelectorCoverage -or
                $RequireLowUpperPreemptsContinuousCoverage -or
                $RequireLowContinuousUnreachedCoverage -or
                $RequireLowContinuousJitteredUnreachedCoverage -or
                $RequireDecodedPolicySourceIdentity -or
                $RequireSupplementalPolicyReadmission -or
                $RequireNoSupplementalPolicyReadmission)) {
        $scoreOutput=@(python ./tools/score_synthetic_bpm_reference.py --manifest $reference --observed $observed 2>&1)
        if ($LASTEXITCODE -ne 0) { throw ('Real foobar synthetic BPM evaluation failed: '+($scoreOutput -join '; ')) }
        $scoreOutput | ForEach-Object { Write-Host $_ }
        foreach ($line in $scoreOutput) {
          if ([string]$line -cmatch '^SYNTHETIC_BPM_([A-Z0-9_]+)=([0-9]+)$' -and
              $Matches[1] -cin $script:pilotScoreKeys) {
            $key=$Matches[1]
            if ($scoreEvidence.ContainsKey($key)) { throw 'Duplicate scorer key' }
            $scoreEvidence[$key]=[int]$Matches[2]
          }
        }
        if ($scoreEvidence.Count -ne $script:pilotScoreKeys.Count) {
          throw 'Incomplete native pilot scorer evidence'
        }
      }
      $trace=$inputFile+'.pipeline.jsonl'
      if ($label -eq 'SYNTHETIC_silence' -and
          -not ($scoreOutput -contains 'SYNTHETIC_BPM_NEGATIVE_FALSEACCEPTS=0')) {
        throw 'Safety negative control auto-accepted an unmeasured BPM'
      }
      if (-not (Test-Path -LiteralPath $trace -PathType Leaf)) {
        $reject=$inputFile+'.pipeline.reject'
        if (Test-Path -LiteralPath $reject -PathType Leaf) {
          $marker=[IO.File]::ReadAllText($reject,[Text.Encoding]::ASCII)
          if ($marker -cnotmatch '^SMART_TEMPO_CI_TRACE_REJECT_LINE=[0-9]+\r?\n$') {
            throw 'Malformed native trace rejection witness'
          }
          throw ("Native CI-only trace rejected: "+$marker.Trim())
        }
        throw "Missing native B-pilot lineage for $label"
      }
      $traceAuditArgs=@('--trace',$trace,'--require-windows')
      $traceOutput=@(python ./tools/audit_smart_tempo_ci_pipeline_trace.py @traceAuditArgs 2>&1)
      if ($LASTEXITCODE -ne 0) { throw ('Real foobar native BPM lineage contract failed: '+($traceOutput -join '; ')) }
      if (-not ($traceOutput -contains 'SMART_TEMPO_TRACE_WRITER_RESOLUTION_NATIVE=1')) {
        throw 'Original foobar native applied-writer decision is not evidenced'
      }
      # CI-only capture is deliberately forced for the fixed synthetic
      # fixtures. A technically green trace with zero rhythmic manual rows
      # would NOT prove the production merge/source-ID path.
      if (-not ($traceOutput -contains 'SMART_TEMPO_TRACE_MANUAL_NATIVE_STATE=REQUESTED_VERIFIED')) {
        throw 'Original host did not execute requested manual-export capture'
      }
      if ($label -cne 'SYNTHETIC_silence') {
        foreach ($key in @('MANUAL_SOURCE_COUNT','MANUAL_EXPORT_COUNT')) {
          $positive=@($traceOutput | Where-Object {
            $_ -cmatch ('^SMART_TEMPO_TRACE_'+$key+'=([1-9][0-9]*)$')
          })
          if ($positive.Count -ne 1) {
            throw ('Native rhythmic manual-export path not exercised: '+$key)
          }
        }
      }
      $traceOutput | ForEach-Object { Write-Host $_ }
      # Each SYNTHETIC case launches its own original foobar process.
      # Read one native resource event and bind its analysis_id to this case.
      if ($label -cmatch '^SYNTHETIC_(pulse_60|pulse_128|pulse_120_sparse|silence|probe_72_regular|probe_104_offbeat|probe_132_swing|probe_156_half_pulse|probe_90_polyrhythm|probe_150_sparse|exact_half_2to1_rational_grid)$') {
        $resourceCase=$Matches[1]
        $resourceSha=((& git rev-parse HEAD) | Out-String).Trim().ToLowerInvariant()
        $fixtureHash=(Get-FileHash -LiteralPath $inputFile -Algorithm SHA256).Hash.ToLowerInvariant()
        $resourceOutput=@(python ./tools/audit_smart_tempo_b_resources.py --trace $trace --case $resourceCase --architecture $Architecture --source-sha $resourceSha --expected-fixture-sha256 $fixtureHash 2>&1)
        if ($LASTEXITCODE -ne 0 -or $resourceOutput.Count -ne 1) {
          throw ('Native case resource extraction failed: '+($resourceOutput -join '; '))
        }
        $resourceRow=$resourceOutput[0] | ConvertFrom-Json
        if ($resourceRow.case -cne $resourceCase -or $resourceRow.architecture -cne $Architecture -or $resourceRow.source_sha -cne $resourceSha) {
          throw 'Native resource case identity mismatch'
        }
        [void]$script:resourceEvidence.Add($resourceRow)
        if ($null -eq $script:firstResourceTrace) {
          $script:firstResourceTrace=$trace
          $script:firstResourceHash=$fixtureHash
        } elseif ($script:firstResourceHash -cne $fixtureHash) {
          $swapped=@(python ./tools/audit_smart_tempo_b_resources.py --trace $script:firstResourceTrace --case $resourceCase --architecture $Architecture --source-sha $resourceSha --expected-fixture-sha256 $fixtureHash 2>&1)
          if ($LASTEXITCODE -ne 2 -or ($swapped -join ' ') -notmatch 'native fixture SHA256 does not match expected case input') {
            throw 'Swapped original-host trace did not fail the fixture identity check'
          }
          Write-Host ("SMART_TEMPO_NATIVE_RESOURCE_TRACE_SWAP_{0}=REJECTED" -f $Architecture)
        }
      }

      # Mutation battery runs on the *actual* native-host trace, not only
      # on a fabricated unit-test event list. It must reject corrupted
      # source IDs, decoder windows, policy/witness and write-guard evidence.
      $mutationArgs=@('--trace',$trace,'--require-windows')
      $mutationOutput=@(python ./tools/audit_smart_tempo_native_mutations.py @mutationArgs 2>&1)
      $mutationMarker=@($mutationOutput | Where-Object {
        $_ -ceq 'SMART_TEMPO_NATIVE_MUTATION_GATE=PASS'
      })
      $mutationCounts=@($mutationOutput | Where-Object {
        $_ -cmatch '^SMART_TEMPO_NATIVE_MUTATIONS_REJECTED=([0-9]+)$'
      })
      if ($LASTEXITCODE -ne 0 -or $mutationMarker.Count -ne 1 -or
          $mutationCounts.Count -ne 1 -or
          [int]($mutationCounts[0] -replace '^.*=', '') -lt 19) {
        throw ('Original-host adversarial lineage gate failed: '+($mutationOutput -join '; '))
      }
      $mutationOutput | ForEach-Object { Write-Host $_ }
      # Independent post-host recall audit: the predeclared reference BPM is
      # read only by this Python scorer AFTER the native worker has exited.
      # Crucially, neither MIR, Policy nor the host component sees the oracle.
      $recallSeen=@{}
      if (-not ($RequireLowPulseCoverage -or
                $RequireLowUpperPreemptsContinuousCoverage -or
                $RequireNoLowContinuousCoverage -or $RequireRawSelectorCoverage -or
                $RequireNoRawSelectorCoverage -or $RequireLowContinuousUnreachedCoverage -or
                $RequireLowContinuousJitteredUnreachedCoverage -or
                $RequireDecodedPolicySourceIdentity -or
                $RequireSupplementalPolicyReadmission -or
                $RequireNoSupplementalPolicyReadmission)) {
        # Oracle attribution is post-host and applies to the original pilot
        # and prospective six-case board, never to live DSP/Policy selection.
        $recallOutput=@(python ./tools/audit_smart_tempo_b_candidate_recall.py --manifest $reference --observed $observed --trace $trace --case $label.Substring(10) 2>&1)
        if ($LASTEXITCODE -ne 0 -or
            @($recallOutput | Where-Object { $_ -ceq 'SMART_TEMPO_B_RECALL_VERIFIED=1' }).Count -ne 1) {
          throw ('Native source/ground-truth recall audit failed: '+($recallOutput -join '; '))
        }
        # Independent native-ID comparator attribution must complete before
        # any reference-conditioned summary is treated as usable evidence.
        if (@($recallOutput | Where-Object {
            $_ -ceq 'SMART_TEMPO_B_RECALL_PRIMARY_COMPARATOR_PROVENANCE=PASS'
          }).Count -ne 1 -or
          @($recallOutput | Where-Object {
            $_ -cmatch '^SMART_TEMPO_B_RECALL_PRIMARY_COMPARATOR_DIAGNOSIS=(reference_primary_selected|reference_missing_cluster|reference_not_ranked|reference_ranked_lost|reference_won_nonterminal_family|negative_no_candidates)$'
          }).Count -ne 1) {
          throw 'Native reference-to-executed-comparator attribution incomplete'
        }
        $recallOutput | ForEach-Object { Write-Host $_ }
        # Join source-stage diagnosis to the same native case as the frozen
        # counterfactual decisions. Only fixed enums and bounded counts.
        foreach ($line in $recallOutput) {
          if ([string]$line -cmatch '^SMART_TEMPO_B_RECALL_(ROOT_CAUSE_STAGE|PRIMARY_COMPARATOR_DIAGNOSIS|RAW_NEAR_020|CLUSTER_NEAR_020|POLICY_BOARD_NEAR_020|PRIMARY_NEAR_020|POLICY_NEAR_020|FINAL_ACCEPTED_NEAR_020)=([a-z0-9_]+)$') {
            $key=$Matches[1]; $value=$Matches[2]
            if ($recallSeen.ContainsKey($key)) { throw 'Duplicate causal recall field' }
            if ($key -cin @('ROOT_CAUSE_STAGE','PRIMARY_COMPARATOR_DIAGNOSIS')) {
              $recallSeen[$key]=$value
            } elseif ($value -cmatch '^[0-9]+$') {
              $recallSeen[$key]=[int]$value
            } else { throw 'Malformed causal recall denominator' }
          }
        }
        if ($recallSeen.Count -ne 8) { throw 'Incomplete original-host causal recall' }
      }
      $traceEvidence=@{}
      $rawTraceEvidence=@{}
      foreach ($line in $traceOutput) {
        if ([string]$line -cmatch '^SMART_TEMPO_TRACE_([A-Z0-9_]+)=([A-Za-z0-9_.]+)$') {
          $key=$Matches[1]; $value=$Matches[2]
          if ($key -cin $script:pilotTraceKeys) {
            $bucket=$traceEvidence
          } elseif (($RequireNoLowContinuousCoverage -or
                     $RequireLowUpperPreemptsContinuousCoverage -or
                     $RequireLowContinuousUnreachedCoverage -or
                     $RequireLowContinuousJitteredUnreachedCoverage) -and
                    $key -cin $script:lowRouteTraceKeys) {
            $bucket=$traceEvidence
          } elseif ($key -cin $script:rawTraceKeys) {
            $bucket=$rawTraceEvidence
          } else { continue }
          if ($bucket.ContainsKey($key)) { throw 'Duplicate trace key' }
          if ($key -in @('PHASE_B_CAUSAL_COMPLETENESS','WRITER_REASON')) {
            $bucket[$key]=$value
          } elseif ($key -in @('PROCESS_CPU_SECONDS','PROCESS_PEAK_RSS_BYTES')) {
            $bucket[$key]=[double]::Parse($value,[Globalization.CultureInfo]::InvariantCulture)
          } elseif ($value -cmatch '^[0-9]+$') {
            $bucket[$key]=[int]$value
          } else { throw 'Malformed trace counter' }
        }
      }
      foreach ($required in @('NATIVE_SOURCE_INVENTORY_VERIFIED','RAW','COLLAPSED',
          'WRITE_GUARD_BLOCKED','PHASE_B_CAUSAL_COMPLETENESS','DECODED_WINDOWS',
          'DECLARED_WINDOWS','WINDOWS_COMPLETE','FINAL_ACCEPT',
          'PROCESS_CPU_SECONDS','PROCESS_PEAK_RSS_BYTES',
          'WRITER_RESOLUTION_NATIVE','WRITER_SOURCE_INDEXED',
          'WRITER_SOURCE_UNINDEXED','WRITER_POLICY_APPLIED','WRITER_REASON')) {
        if (-not $traceEvidence.ContainsKey($required)) {
          throw "Incomplete native pilot trace evidence: $required"
        }
      }
      if ($traceEvidence['WRITER_RESOLUTION_NATIVE'] -ne 1 -or
          ($traceEvidence['WRITER_SOURCE_INDEXED'] +
           $traceEvidence['WRITER_SOURCE_UNINDEXED']) -ne
          $traceEvidence['FINAL_ACCEPT']) {
        throw 'Applied writer identity conservation failed'
      }
      if ($RequireDecodedPolicySourceIdentity -or
          $RequireSupplementalPolicyReadmission -or
          $RequireNoSupplementalPolicyReadmission) {
        foreach ($key in @('SUPPLEMENTAL_SELECTED_SOURCES',
                           'POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE',
                           'WRITER_SOURCE_INDEXED','WRITER_SOURCE_UNINDEXED',
                           'WRITER_POLICY_APPLIED','WRITER_REASON',
                           'INDEXED_NATIVE_FINAL_WITNESS',
                           'INDEXED_SUPPLEMENTAL_FINAL_WITNESS',
                           'UNINDEXED_SUPPLEMENTAL_FINAL_WITNESS')) {
          if (-not $traceEvidence.ContainsKey($key)) {
            throw "Missing native supplemental source evidence: $key"
          }
        }
        if ($RequireDecodedPolicySourceIdentity) {
          if ($traceEvidence['SUPPLEMENTAL_SELECTED_SOURCES'] -ne 0 -or
              $traceEvidence['POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE'] -ne 0 -or
              $traceEvidence['WRITER_SOURCE_INDEXED'] -lt 1 -or
              $traceEvidence['WRITER_SOURCE_UNINDEXED'] -ne 0 -or
              $traceEvidence['WRITER_POLICY_APPLIED'] -ne 0 -or
              $traceEvidence['WRITER_REASON'] -cne 'mir_primary' -or
              $traceEvidence['INDEXED_NATIVE_FINAL_WITNESS'] -ne 1 -or
              $traceEvidence['INDEXED_SUPPLEMENTAL_FINAL_WITNESS'] -ne 0 -or
              $traceEvidence['UNINDEXED_SUPPLEMENTAL_FINAL_WITNESS'] -ne 0) {
            throw 'Decoded original host did not preserve the indexed native primary source without inventing supplemental Policy provenance'
          }
          Write-Host ("SMART_TEMPO_NATIVE_POLICY_SOURCE_IDENTITY_{0}=PASS" -f $Architecture)
        }
        if ($RequireNoSupplementalPolicyReadmission) {
          if ($traceEvidence['SUPPLEMENTAL_SELECTED_SOURCES'] -ne 0 -or
              $traceEvidence['POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE'] -ne 0 -or
              $traceEvidence['INDEXED_SUPPLEMENTAL_FINAL_WITNESS'] -ne 0 -or
              $traceEvidence['WRITER_REASON'] -ceq 'mir_writer_override') {
            throw 'Unmatched decoded route unexpectedly selected a supplemental Policy writer'
          }
          Write-Host ("SMART_TEMPO_NATIVE_SUPPLEMENTAL_POLICY_NEGATIVE_{0}=PASS" -f $Architecture)
        }
        if ($RequireSupplementalPolicyReadmission) {
          if ($traceEvidence['SUPPLEMENTAL_SELECTED_SOURCES'] -ne 1 -or
              $traceEvidence['POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE'] -ne 1 -or
              $traceEvidence['WRITER_SOURCE_INDEXED'] -lt 1 -or
              $traceEvidence['WRITER_SOURCE_UNINDEXED'] -ne 0 -or
              $traceEvidence['WRITER_POLICY_APPLIED'] -ne 1 -or
              $traceEvidence['WRITER_REASON'] -cne 'mir_writer_override' -or
              $traceEvidence['INDEXED_NATIVE_FINAL_WITNESS'] -ne 1 -or
              $traceEvidence['INDEXED_SUPPLEMENTAL_FINAL_WITNESS'] -ne 1 -or
              $traceEvidence['UNINDEXED_SUPPLEMENTAL_FINAL_WITNESS'] -ne 0) {
            throw 'Decoded host did not prove a selected supplemental source through the indexed terminal writer'
          }
          $nativeRows=@(Get-Content -LiteralPath $trace | ForEach-Object { $_ | ConvertFrom-Json })
          $selected=@($nativeRows | Where-Object stage -CEQ 'supplemental_candidate')
          if ($selected.Count -ne 1 -or $selected[0].candidate_id -notmatch '^c[0-9]+$' -or
              $selected[0].parent_candidate_ids.Count -ne 1) {
            throw 'Positive supplemental trace lacks one selected native candidate/source parent'
          }
          $sourceId=[string]$selected[0].candidate_id
          $diagnosticId=[string]$selected[0].parent_candidate_ids[0]
          $diagnostics=@($nativeRows | Where-Object {
            $_.stage -CEQ 'supplemental_diagnostic' -and $_.candidate_id -CEQ $diagnosticId
          })
          $pointer=@($nativeRows | Where-Object stage -CEQ 'policy_pointer')
          $terminal=@($nativeRows | Where-Object stage -CEQ 'policy_terminal')
          $writer=@($nativeRows | Where-Object stage -CEQ 'writer_resolution')
          $witness=@($nativeRows | Where-Object stage -CEQ 'measured_witness')
          if ($diagnostics.Count -ne 1 -or
              $diagnostics[0].reason_code -cnotin @('partial_bar_aggregate_source','partial_bar_topk_source') -or
              $diagnostics[0].metrics.route_matched -ne 1 -or
              $diagnostics[0].metrics.generic_route -ne 0 -or
              $diagnostics[0].metrics.comparison_gain -le 0 -or
              $pointer.Count -ne 1 -or
              $pointer[0].reason_code -cne 'pointer_native_supplemental_consistent' -or
              $pointer[0].parent_candidate_ids.Count -ne 1 -or
              $pointer[0].parent_candidate_ids[0] -cne $sourceId -or
              $terminal.Count -ne 1 -or $terminal[0].reason_code -cne 'writer_override' -or
              $terminal[0].parent_candidate_ids.Count -ne 1 -or
              $terminal[0].parent_candidate_ids[0] -cne $sourceId -or
              $writer.Count -ne 1 -or $writer[0].reason_code -cne 'mir_writer_override' -or
              $writer[0].parent_candidate_ids.Count -ne 1 -or
              $writer[0].parent_candidate_ids[0] -cne $sourceId -or
              $witness.Count -ne 1 -or
              $witness[0].reason_code -cne 'indexed_native_witness' -or
              $witness[0].parent_candidate_ids -cnotcontains $sourceId) {
            throw 'Decoded supplemental readmission lacks route, measured gain, or same-source terminal identity'
          }
          Write-Host ("SMART_TEMPO_NATIVE_SUPPLEMENTAL_POLICY_POSITIVE_{0}_{1}=PASS;SOURCE={2};GAIN={3}" -f `
            $Architecture,$label,$sourceId,$diagnostics[0].metrics.comparison_gain)
        }
      }
      Write-Host ("SMART_TEMPO_NATIVE_WRITER_RESOLUTION_{0}_{1}=PASS" -f $Architecture,$label)
      # Independently replay source-ID comparator fates without oracle labels.
      # The per-source partition must reconcile with the native inventory.
      # This does NOT claim first-decisive-veto completeness.
      $fateArgs=@('--trace',$trace,'--require-windows')
      $fateOutput=@(python ./tools/audit_smart_tempo_b_candidate_fates.py @fateArgs 2>&1)
      if ($LASTEXITCODE -ne 0 -or
          @($fateOutput | Where-Object { $_ -ceq 'SMART_TEMPO_B_FATES_LEDGER=PASS' }).Count -ne 1) {
        throw ('Original-host source-ID candidate-fate ledger failed: '+($fateOutput -join '; '))
      }
      $fateOutput | ForEach-Object { Write-Host $_ }
      $fateCounts=@{}
      foreach ($line in $fateOutput) {
        if ([string]$line -cmatch '^SMART_TEMPO_B_FATES_([A-Z_]+)=([0-9]+)$') {
          if ($fateCounts.ContainsKey($Matches[1])) { throw 'Duplicate candidate-fate counter' }
          $fateCounts[$Matches[1]]=[int]$Matches[2]
        }
      }
      foreach ($required in @('TOTAL','SELECTED','UNSELECTED_POOL_WINNER',
          'DISPLACED_WINNER','COMPARATOR_LOSER','GATE_ONLY','UNVISITED',
          'FIRST_DECISIVE_VETO_UNPROVEN','READMITTED_SOURCES',
          'READMITTED_RANKED_SOURCES','READMITTED_COMPARATOR_WINNERS',
          'READMITTED_FINAL_SELECTED','READMITTED_WINNER_SELECTED')) {
        if (-not $fateCounts.ContainsKey($required)) {
          throw "Missing source-ID fate counter: $required"
        }
      }
      if ($fateCounts['TOTAL'] -ne $traceEvidence['COLLAPSED'] -or
          $fateCounts['FIRST_DECISIVE_VETO_UNPROVEN'] -ne $traceEvidence['COLLAPSED'] -or
          ($fateCounts['SELECTED']+$fateCounts['UNSELECTED_POOL_WINNER']+
           $fateCounts['DISPLACED_WINNER']+$fateCounts['COMPARATOR_LOSER']+
           $fateCounts['GATE_ONLY']+$fateCounts['UNVISITED']) -ne $fateCounts['TOTAL']) {
        throw 'Source-ID fate conservation or unresolved-veto status contradicted'
      }
      # Actual original-host evidence: report the joint native identity,
      # without pretending the current fixture set guarantees a rescue winner.
      if ($fateCounts['READMITTED_WINNER_SELECTED'] -gt $fateCounts['READMITTED_FINAL_SELECTED'] -or
          $fateCounts['READMITTED_WINNER_SELECTED'] -gt $fateCounts['READMITTED_COMPARATOR_WINNERS'] -or
          $fateCounts['READMITTED_FINAL_SELECTED'] -gt 1 -or
          $fateCounts['READMITTED_FINAL_SELECTED'] -gt $fateCounts['SELECTED'] -or
          $fateCounts['READMITTED_RANKED_SOURCES'] -gt $fateCounts['READMITTED_SOURCES'] -or
          $fateCounts['READMITTED_COMPARATOR_WINNERS'] -gt $fateCounts['READMITTED_RANKED_SOURCES']) {
        throw 'Original-host readmission/source fate joint conservation failed'
      }
      Write-Host ("SMART_TEMPO_NATIVE_READMITTED_FINAL_{0}_{1}={2}" -f $Architecture,$label,$fateCounts['READMITTED_FINAL_SELECTED'])
      Write-Host ("SMART_TEMPO_NATIVE_READMITTED_WINNER_SELECTED_{0}_{1}={2}" -f $Architecture,$label,$fateCounts['READMITTED_WINNER_SELECTED'])
      $shadowEvidence=@{}
      if (-not ($RequireLowPulseCoverage -or
                $RequireLowUpperPreemptsContinuousCoverage -or
                $RequireNoLowContinuousCoverage -or $RequireRawSelectorCoverage -or
                $RequireNoRawSelectorCoverage -or $RequireLowContinuousUnreachedCoverage -or
                $RequireLowContinuousJitteredUnreachedCoverage -or
                $RequireDecodedPolicySourceIdentity -or
                $RequireNoSupplementalPolicyReadmission)) {
        # Shadow models run ONLY after actual worker completion, using the
        # frozen case oracle solely to SCORE predictions after selection.
        $shadowOutput=@(python ./tools/audit_smart_tempo_b_shadow_rank.py --manifest $reference --observed $observed --trace $trace --case $label.Substring(10) 2>&1)
        if ($LASTEXITCODE -ne 0 -or
            @($shadowOutput | Where-Object { $_ -ceq 'SMART_TEMPO_B_SHADOW_VERIFIED=1' }).Count -ne 1) {
          throw ('Synthetic source-only shadow audit failed: '+($shadowOutput -join '; '))
        }
        $shadowOutput | ForEach-Object { Write-Host $_ }
        # Same measured native source board; independent post-host selector/policy
        # counterfactuals. No mutation to BPM, component or writer.
        $ablationOutput=@(python ./tools/audit_smart_tempo_b_decision_ablations.py --manifest $reference --observed $observed --trace $trace --case $label.Substring(10) 2>&1)
        if ($LASTEXITCODE -ne 0 -or
            @($ablationOutput | Where-Object { $_ -ceq 'SMART_TEMPO_B_ABLATIONS_VERIFIED=1' }).Count -ne 1) {
          throw ('Independent native Selector/Policy ablations failed: '+($ablationOutput -join '; '))
        }
        $ablationSeen=@{}
        foreach ($line in $ablationOutput) {
          if ([string]$line -cmatch '^SMART_TEMPO_B_ABLATION_(NATIVE_FINAL|PRIMARY_ONLY|COMBINED|AGREEMENT_ONLY)_(ACCEPTED|HELD|CORRECT_005|CORRECT_020|WRONG_AUTO|FALSE_ACCEPT)=([01])$') {
            $key=$Matches[1]+'_'+$Matches[2]
            if ($ablationSeen.ContainsKey($key)) { throw 'Duplicate native ablation result' }
            $ablationSeen[$key]=[int]$Matches[3]
          }
        }
        if ($ablationSeen.Count -ne 24) { throw 'Missing/inconsistent native ablation evidence' }
        foreach ($model in @('NATIVE_FINAL','PRIMARY_ONLY','COMBINED','AGREEMENT_ONLY')) {
          if (($ablationSeen[$model+'_ACCEPTED']+$ablationSeen[$model+'_HELD']) -ne 1 -or
              ($ablationSeen[$model+'_CORRECT_005'] -gt $ablationSeen[$model+'_CORRECT_020']) -or
              ($ablationSeen[$model+'_FALSE_ACCEPT'] -gt $ablationSeen[$model+'_ACCEPTED'])) {
            throw 'Contradictory native ablation classification'
          }
        }
        $ablationOutput | ForEach-Object { Write-Host $_ }
        foreach ($line in $shadowOutput) {
          if ([string]$line -cmatch '^SMART_TEMPO_B_SHADOW_([A-Z0-9_]+)=([0-9]+)$' -and
              $Matches[1] -cin $script:pilotShadowKeys) {
            if ($shadowEvidence.ContainsKey($Matches[1])) {
              throw 'Duplicate shadow model evidence'
            }
            $shadowEvidence[$Matches[1]]=[int]$Matches[2]
          }
        }
        if ($shadowEvidence.Count -ne $script:pilotShadowKeys.Count) {
          throw 'Missing independent shadow model counter'
        }
        if ($shadowEvidence['CANDIDATES'] -ne $traceEvidence['COLLAPSED'] -or
            $shadowEvidence['NATIVE_FINAL_CORRECT'] -ne $scoreEvidence['ACCEPTED_WITHIN_0_20_BPM']) {
          throw 'Shadow source cardinality/final BPM diverges from original host'
        }
        Write-Host ("SMART_TEMPO_B_SHADOW_{0}_{1}=PASS" -f $Architecture,$label)
      }
      if ($RequireNoLowContinuousCoverage -or
          $RequireLowUpperPreemptsContinuousCoverage -or
          $RequireLowContinuousUnreachedCoverage -or
          $RequireLowContinuousJitteredUnreachedCoverage) {
        foreach ($key in @('NATIVE_LOW_CONTINUOUS_COMPLETE_INVOCATIONS',
                           'NATIVE_LOW_CONTINUOUS_BRANCH_VETO_SOURCES',
                           'NATIVE_LOW_CONTINUOUS_RESCUE_WINNERS',
                           'SELECTOR_COMPARE_LOW_CONTINUOUS_WINS',
                           'SELECTOR_COMPARE_LOW_CONTINUOUS_LOSSES')) {
          if (-not $traceEvidence.ContainsKey($key)) {
            throw "Missing native low-continuous evidence: $key"
          }
        }
        $invocations=$traceEvidence['NATIVE_LOW_CONTINUOUS_COMPLETE_INVOCATIONS']
        $vetoes=$traceEvidence['NATIVE_LOW_CONTINUOUS_BRANCH_VETO_SOURCES']
        $winners=$traceEvidence['NATIVE_LOW_CONTINUOUS_RESCUE_WINNERS']
        $wins=$traceEvidence['SELECTOR_COMPARE_LOW_CONTINUOUS_WINS']
        $losses=$traceEvidence['SELECTOR_COMPARE_LOW_CONTINUOUS_LOSSES']
        if ($RequireLowContinuousJitteredUnreachedCoverage) {
          foreach ($key in @('NATIVE_LOW_UPPER_COMPLETE_INVOCATIONS',
                             'NATIVE_LOW_UPPER_RANKED_SOURCES',
                             'NATIVE_LOW_UPPER_CONTINUED_TO_THRESHOLD')) {
            if (-not $traceEvidence.ContainsKey($key)) {
              throw "Missing native low-upper evidence: $key"
            }
          }
          if ($traceEvidence['NATIVE_LOW_UPPER_COMPLETE_INVOCATIONS'] -lt 1 -or
              $traceEvidence['NATIVE_LOW_UPPER_RANKED_SOURCES'] -lt 1 -or
              $traceEvidence['NATIVE_LOW_UPPER_CONTINUED_TO_THRESHOLD'] -ne 0 -or
              $traceEvidence['NATIVE_LOW_UPPER_FINAL_LANE_DECISIVE_VETO_SOURCES'] -lt 1 -or
              $traceEvidence['NATIVE_LOW_UPPER_PROVISIONAL_EXCLUSION_SOURCES'] -ne 0 -or
              $traceEvidence['NATIVE_LOW_UPPER_BRANCH_VETO_UNRESOLVED_SOURCES'] -ne 0 -or
              $traceEvidence['NATIVE_LOW_UPPER_NEVER_VISITED_SOURCES'] -ne 0 -or
              $invocations -ne 0 -or $vetoes -ne 0 -or $winners -ne 0 -or
              $wins -ne 0 -or $losses -ne 0) {
            throw "Jittered decoded WAV did not preserve the observed upper-pool preemption: upper=$($traceEvidence['NATIVE_LOW_UPPER_RANKED_SOURCES']) continued=$($traceEvidence['NATIVE_LOW_UPPER_CONTINUED_TO_THRESHOLD']) invocations=$invocations winners=$winners wins=$wins losses=$losses"
          }
          Write-Host ("SMART_TEMPO_NATIVE_LOW_CONTINUOUS_JITTERED_UNREACHED_{0}=PASS" -f $Architecture)
        } elseif ($RequireLowContinuousUnreachedCoverage) {
          if ($invocations -ne 0 -or $vetoes -ne 0 -or $winners -ne 0 -or
              $wins -ne 0 -or $losses -ne 0) {
            throw "96 BPM route unexpectedly entered low-continuous rescue: invocations=$invocations vetoes=$vetoes winners=$winners comparisons=$($wins+$losses)"
          }
          Write-Host ("SMART_TEMPO_NATIVE_LOW_CONTINUOUS_UNREACHED_{0}=PASS" -f $Architecture)
        } elseif ($RequireLowUpperPreemptsContinuousCoverage) {
          foreach ($key in @('NATIVE_LOW_UPPER_COMPLETE_INVOCATIONS',
                             'NATIVE_LOW_UPPER_RANKED_SOURCES',
                             'NATIVE_LOW_UPPER_CONTINUED_TO_THRESHOLD')) {
            if (-not $traceEvidence.ContainsKey($key)) {
              throw "Missing native low-upper evidence: $key"
            }
          }
          if ($traceEvidence['NATIVE_LOW_UPPER_COMPLETE_INVOCATIONS'] -lt 1 -or
              $traceEvidence['NATIVE_LOW_UPPER_RANKED_SOURCES'] -lt 1 -or
              $traceEvidence['NATIVE_LOW_UPPER_CONTINUED_TO_THRESHOLD'] -ne 0 -or
              $traceEvidence['NATIVE_LOW_UPPER_FINAL_LANE_DECISIVE_VETO_SOURCES'] -lt 1 -or
              $traceEvidence['NATIVE_LOW_UPPER_PROVISIONAL_EXCLUSION_SOURCES'] -ne 0 -or
              $traceEvidence['NATIVE_LOW_UPPER_BRANCH_VETO_UNRESOLVED_SOURCES'] -ne 0 -or
              $traceEvidence['NATIVE_LOW_UPPER_NEVER_VISITED_SOURCES'] -ne 0 -or
              $invocations -ne 0 -or $vetoes -ne 0 -or $winners -ne 0 -or
              $wins -ne 0 -or $losses -ne 0) {
            throw 'Observed native upper low-pulse winner did not preempt the continuous rescue as expected'
          }
          Write-Host ("SMART_TEMPO_NATIVE_LOW_UPPER_PREEMPTS_CONTINUOUS_{0}=PASS" -f $Architecture)
        } elseif ($invocations -ne 0 -or $vetoes -ne 0 -or $winners -ne 0 -or
                  $wins -ne 0 -or $losses -ne 0) {
          throw "Low-only Chill control unexpectedly entered continuous rescue: invocations=$invocations vetoes=$vetoes winners=$winners comparisons=$($wins+$losses)"
        } else {
          Write-Host ("SMART_TEMPO_NATIVE_LOW_CONTINUOUS_NEGATIVE_{0}=PASS" -f $Architecture)
        }
      }
      if ($RequireLowPulseCoverage) {
        # The real CUE -> title-format -> default genre mapper must choose
        # the native low-pulse selector, never a synthetic C++ route override.
        foreach ($key in @('SELECTOR_LOW_BESTBY_EPISODES',
                           'SELECTOR_COMPARE_LOW_WINS',
                           'SELECTOR_COMPARE_LOW_LOSSES')) {
          if (-not $traceEvidence.ContainsKey($key)) {
            throw "Missing native low-pulse evidence: $key"
          }
        }
        $episodes=$traceEvidence['SELECTOR_LOW_BESTBY_EPISODES']
        $wins=$traceEvidence['SELECTOR_COMPARE_LOW_WINS']
        $losses=$traceEvidence['SELECTOR_COMPARE_LOW_LOSSES']
        if ($episodes -lt 1 -or $wins -lt 1 -or ($wins+$losses) -lt 1) {
          throw "Real CUE genre route did not exercise low selector: episodes=$episodes wins=$wins losses=$losses"
        }
        Write-Host ("SMART_TEMPO_NATIVE_LOW_PULSE_{0}_EPISODES={1}" -f $Architecture,$episodes)
        Write-Host ("SMART_TEMPO_NATIVE_LOW_PULSE_{0}_COMPARISONS={1}" -f $Architecture,($wins+$losses))
        Write-Host ("SMART_TEMPO_NATIVE_LOW_PULSE_{0}=PASS" -f $Architecture)
      } elseif ($RequireRawSelectorCoverage) {
        # This must be an ACTUAL decoded-audio selector, not the fabricated
        # in-process raw-fallback test. The independent trace automaton has
        # already replayed every raw gate and raw-to-cluster pointer.
        foreach ($key in @('NATIVE_RAW_COMPLETE_INVOCATIONS',
                           'NATIVE_RAW_OBJECT_BRIDGE_VERIFIED',
                           'NATIVE_RAW_COMPARED_SOURCES',
                           'NATIVE_RAW_READMITTED_DISPLACED_INCUMBENT_FINAL',
                           'SELECTOR_COMPARE_RAW_WINS',
                           'SELECTOR_COMPARE_RAW_LOSSES')) {
          if (-not $rawTraceEvidence.ContainsKey($key)) {
            throw "Missing actual WAV-host raw selector evidence: $key"
          }
        }
        $wins=$rawTraceEvidence['SELECTOR_COMPARE_RAW_WINS']
        $losses=$rawTraceEvidence['SELECTOR_COMPARE_RAW_LOSSES']
        $readmittedFinal=$rawTraceEvidence['NATIVE_RAW_READMITTED_DISPLACED_INCUMBENT_FINAL']
        if ($rawTraceEvidence['NATIVE_RAW_COMPLETE_INVOCATIONS'] -ne 1 -or
            $readmittedFinal -ne [int]$RequireRawReadmission.IsPresent -or
            ($RequireRawReadmission -and $wins -lt 2) -or
            $rawTraceEvidence['NATIVE_RAW_OBJECT_BRIDGE_VERIFIED'] -ne 1 -or
            $wins -lt 1 -or
            $rawTraceEvidence['NATIVE_RAW_COMPARED_SOURCES'] -ne ($wins+$losses)) {
          throw 'Original WAV/CUE host did not execute a complete raw selector and native object bridge'
        }
        if ($RequireRawReadmission) {
          $resource=@(Get-Content -LiteralPath $trace | ForEach-Object {
            $event=$_ | ConvertFrom-Json
            if ($event.stage -ceq 'resource_usage') { $event }
          })
          $inputHash=(Get-FileHash -LiteralPath $inputFile -Algorithm SHA256).Hash.ToLowerInvariant()
          if ($resource.Count -ne 1 -or $resource[0].fixture_sha256 -cne $inputHash) {
            throw 'Decoded RAW readmission trace does not match the generated CUE'
          }
          Write-Host ("SMART_TEMPO_NATIVE_DECODED_RAW_READMISSION_{0}=PASS" -f $Architecture)
        }
        Write-Host ("SMART_TEMPO_NATIVE_RAW_WAV_READMITTED_FINAL_{0}={1}" -f $Architecture,$readmittedFinal)
        Write-Host ("SMART_TEMPO_NATIVE_RAW_WAV_HOST_{0}=PASS" -f $Architecture)
      } elseif ($RequireNoRawSelectorCoverage) {
        # Independent decoded-WAV negative: the same numeric board must NOT
        # enter RAW without a matched non-generic Acapella source context.
        foreach ($key in $script:rawTraceKeys) {
          if (-not $rawTraceEvidence.ContainsKey($key) -or
              $rawTraceEvidence[$key] -ne 0) {
            throw "Original WAV/CUE unexpectedly entered RAW selector: $key"
          }
        }
        Write-Host ("SMART_TEMPO_NATIVE_RAW_NEGATIVE_{0}_{1}=PASS" -f $Architecture,$label)
      } elseif ($RequireDecodedPolicySourceIdentity) {
        Write-Host ("SMART_TEMPO_NATIVE_POLICY_SOURCE_IDENTITY_{0}_{1}=PASS" -f $Architecture,$label)
      } elseif ($RequireNoSupplementalPolicyReadmission) {
        Write-Host ("SMART_TEMPO_NATIVE_SUPPLEMENTAL_POLICY_NEGATIVE_{0}_{1}=PASS" -f $Architecture,$label)
      } elseif ($RequireLowContinuousUnreachedCoverage) {
        Write-Host ("SMART_TEMPO_LOW_CONTINUOUS_ROUTE_COVERAGE_{0}_{1}=PASS" -f $Architecture,$label)
      } elseif ($RequireLowContinuousJitteredUnreachedCoverage) {
        Write-Host ("SMART_TEMPO_LOW_CONTINUOUS_ROUTE_COVERAGE_{0}_{1}=PASS" -f $Architecture,$label)
      } elseif ($RequireNoLowContinuousCoverage -or
                $RequireLowUpperPreemptsContinuousCoverage) {
        Write-Host ("SMART_TEMPO_LOW_CONTINUOUS_ROUTE_COVERAGE_{0}_{1}=PASS" -f $Architecture,$label)
      } else {
        $caseId=$label.Substring(10)
        if ($caseId -cin @('pulse_60','pulse_128','pulse_120_sparse','silence')) {
          # The original four-case Phase-B pilot is never enlarged retrospectively.
          [void]$script:pilotEvidence.Add([pscustomobject]@{
            case=$caseId;score=$scoreEvidence;trace=$traceEvidence;
            shadow=$shadowEvidence;media_no_write=$true
          })
          Write-Host ("SMART_TEMPO_NATIVE_B_PILOT_TRACE_{0}_{1}=PASS" -f $Architecture,$label)
        } elseif ($caseId -cin $script:prospectiveCases) {
          # Counterfactual models were frozen before this WAV was analyzed.
          # Only bounded binary counts leave this disposable host case.
          [void]$script:prospectiveEvidence.Add([pscustomobject]@{
            case=$caseId;ablation=$ablationSeen;recall=$recallSeen;media_no_write=$true
          })
          Write-Host ("SMART_TEMPO_PROSPECTIVE_TRACE_{0}_{1}=PASS" -f $Architecture,$label)
        } else { throw 'Unknown synthetic research cohort' }
      }
      Write-Host 'SMART_TEMPO_PRIMARY_VETO_INDIVIDUAL_REASONS=UNMEASURED'
    }
    Write-Host ("DIAGNOSTIC_MENU_{0}_{1}=PASS" -f $Architecture,$label)
    Write-Host ("DIAGNOSTIC_ROWS_{0}_{1}={2}" -f $Architecture,$label,$rows)
    Write-Host ("MEDIA_WRITE_SAFETY_{0}_{1}=PASS" -f $Architecture,$label)
  } finally {
    if ($null -ne $hostProcess -and -not $hostProcess.HasExited) {
      Stop-Process -Id $hostProcess.Id -Force -ErrorAction SilentlyContinue
      [void]$hostProcess.WaitForExit(5000)
    }
    foreach ($file in $files) { if ((Stamp $file) -cne $baseline[$file]) { throw 'Fixture changed after exit' } }
  }
}
$root=Join-Path $env:RUNNER_TEMP ('smart-tempo-'+$Architecture+'-'+[guid]::NewGuid().ToString('N'))
try {
  New-Item -ItemType Directory $root -Force | Out-Null
  $installer=Join-Path $root 'official.exe'
  Invoke-WebRequest -Uri $spec[0] -OutFile $installer
  if ((Get-FileHash $installer -Algorithm SHA256).Hash -ine $spec[1]) { throw 'Official host hash mismatch' }
  $wav=Join-Path $root 'rhythm.wav'
  $cue=Join-Path $root 'rhythm.cue'
  [byte[]]$audio=[byte[]]::new(16000*40*2)
  for ($beat=0; $beat -lt 80; $beat++) {
    for ($j=0; $j -lt 160; $j++) {
      $p=2*($beat*8000+$j)
      $audio[$p]=[byte]0
      $audio[$p+1]=[byte](($j%2)*90)
    }
  }
  $file=[IO.File]::Open($wav,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  $writer=[IO.BinaryWriter]::new($file)
  try {
    $writer.Write([Text.Encoding]::ASCII.GetBytes('RIFF'))
    $writer.Write([int](36+$audio.Length))
    $writer.Write([Text.Encoding]::ASCII.GetBytes('WAVEfmt '))
    $writer.Write([int]16)
    $writer.Write([UInt16]1)
    $writer.Write([UInt16]1)
    $writer.Write([int]16000)
    $writer.Write([int]32000)
    $writer.Write([UInt16]2)
    $writer.Write([UInt16]16)
    $writer.Write([Text.Encoding]::ASCII.GetBytes('data'))
    $writer.Write([int]$audio.Length)
    $writer.Write($audio)
  } finally { $writer.Dispose();$file.Dispose() }
  [IO.File]::WriteAllLines($cue,@('FILE "rhythm.wav" WAVE','  TRACK 01 AUDIO','    INDEX 01 00:00:00','  TRACK 02 AUDIO','    INDEX 01 00:20:00'),[Text.Encoding]::ASCII)
  Run-Case $installer $root $wav @($wav) 1 'WAV'
  Run-Case $installer $root $cue @($wav,$cue) 2 'CUE'
  # Fixed, small Phase-B causal-coverage pilot, NOT the frozen Phase-C
  # campaign. One fresh original foobar process per synthetic WAV/architecture.
  $pilotCases=@('pulse_60','pulse_128','pulse_120_sparse','silence')
  foreach ($caseId in $pilotCases) {
    $syntheticRoot=Join-Path (Join-Path $root ('pilot-'+$caseId)) 'synthetic-oracle'
    python ./tools/generate_synthetic_bpm_reference.py --output $syntheticRoot --case $caseId
    if ($LASTEXITCODE -ne 0) { throw "Synthetic B-pilot WAV creation failed: $caseId" }
    $reference=Join-Path $syntheticRoot 'reference.json'
    $cases=@((Get-Content -LiteralPath $reference -Raw | ConvertFrom-Json).cases)
    if ($cases.Count -ne 1 -or $cases[0].id -cne $caseId) {
      throw "Unexpected B-pilot oracle identity: $caseId"
    }
    $wavFile=Join-Path $syntheticRoot ($caseId+'.wav')
    if ($V3HostSafety) {
      Run-Case $installer $root $wavFile @($wavFile,$reference) 1 ('SAFETY_'+$caseId)
    } else {
      Run-Case $installer $root $wavFile @($wavFile,$reference) 1 ('SYNTHETIC_'+$caseId)
    }
    if ($caseId -ceq 'pulse_60') {
      # Standard external CUE metadata, using the unchanged default mapper.
      $lowCue=Join-Path $syntheticRoot 'pulse_60_chill.cue'
      if (Test-Path -LiteralPath $lowCue) { throw 'Stale synthetic route CUE' }
      [IO.File]::WriteAllLines($lowCue,@(
        'REM GENRE "Chill"',
        'FILE "pulse_60.wav" WAVE',
        '  TRACK 01 AUDIO',
        '    INDEX 01 00:00:00'
      ),[Text.Encoding]::ASCII)
      if ($V3HostSafety) {
        Run-Case $installer $root $lowCue @($wavFile,$lowCue,$reference) 1 'SAFETY_pulse_60_chill'
      } else {
        Run-Case $installer $root $lowCue @($wavFile,$lowCue,$reference) 1 `
          'SYNTHETIC_pulse_60_chill' -RequireLowPulseCoverage -RequireNoLowContinuousCoverage
      }
    }
  }
  if ($V3HostSafety) {
    # WAV, external two-track CUE, four original pilot carriers including
    # silence, and the original metadata-bearing CUE have exercised the
    # real shared diagnostic menu and blocked Update handler. Run-Case
    # checks media stamps during analysis, after Update and in finally.
    Write-Host ("SMART_TEMPO_SHARED_COMPONENT_UI_NO_WRITE_{0}=PASS;CASES=7;SCOPE=PR45" -f $Architecture)
    # Separate directories prevent stale ready/result/marker reuse across modes.
    foreach ($caseId in @('pulse_128','silence','pulse_60')) {
      $previewRoot=Join-Path (Join-Path $root ('preview-'+$caseId)) 'synthetic-oracle'
      python ./tools/generate_synthetic_bpm_reference.py --output $previewRoot --case $caseId
      if ($LASTEXITCODE -ne 0) { throw 'V3 preview synthetic fixture generation failed' }
      $previewWav=Join-Path $previewRoot ($caseId+'.wav')
      $previewManifest=Join-Path $previewRoot 'reference.json'
      $manifest=@((Get-Content -LiteralPath $previewManifest -Raw | ConvertFrom-Json).cases)
      if ($manifest.Count -ne 1 -or $manifest[0].id -cne $caseId -or
          (Get-FileHash -LiteralPath $previewWav -Algorithm SHA256).Hash -ine $manifest[0].wav_sha256) {
        throw 'V3 preview fixture identity mismatch'
      }
      if ($caseId -ceq 'pulse_128') {
        Run-Case $installer $root $previewWav @($previewWav,$previewManifest) 1 'V3_PREVIEW_PULSE' -V3Preview
      } elseif ($caseId -ceq 'silence') {
        Run-Case $installer $root $previewWav @($previewWav,$previewManifest) 1 'V3_PREVIEW_SILENCE' -V3Preview
      } else {
        $previewCue=Join-Path $previewRoot 'pulse_60_chill.cue'
        [IO.File]::WriteAllLines($previewCue,@('FILE "pulse_60.wav" WAVE','  TRACK 01 AUDIO','    INDEX 01 00:00:00','  TRACK 02 AUDIO','    INDEX 01 00:05:00'),[Text.Encoding]::ASCII)
        Run-Case $installer $root $previewCue @($previewWav,$previewCue,$previewManifest) 2 'V3_PREVIEW_CUE' -V3Preview
      }
    }
    # Reuse frozen PCM. The first six hashes were also observed by the
    # independent R01 native run 49019426028. Next are two prospective
    # octave transitions, then a native octave conflict across a pause.
    # Also exercise two-channel 44.1/48 kHz media under a Unicode directory.
    python -B ./tests/v3_shadow/render_preview_cases.py $root
    if ($LASTEXITCODE -ne 0 -or $script:previewChecks.Count -ne 39) { throw 'Preview music input contract failed' }
    for ($i=0;$i -lt $script:previewChecks.Count;$i++) {
      $folder=Join-Path $root ('audio-'+$i)
      if ($i -in @(9,10)) { $folder=Join-Path $folder ('St'+[char]0x00fc+'ck 1') }
      $wav=Join-Path $folder 'synthetic-oracle\preview-input.wav'
      Run-Case $installer $root $wav @($wav) 1 ('V3_AUDIO_'+$i) -V3Preview
    }
    # Existing public matrix and menu command, ten independent selections.
    # No reference data, expected labels or filenames enter the analyzer.
    python -B ./tests/preview_menu_matrix.py prepare $root
    if ($LASTEXITCODE -ne 0) { throw 'Balanced menu input binding failed' }
    for ($shard=0;$shard -lt 10;$shard++) {
      $batchFiles=@(foreach ($slot in 0..39) {
        Join-Path $root ('balanced-{0}\slot-{1:D2}\synthetic-oracle\preview-input.wav' -f $shard,$slot)
      })
      Run-Case $installer $root $batchFiles[0] $batchFiles 40 ('V3_BALANCED_'+$shard) -V3Preview
    }
    python -B ./tests/preview_menu_matrix.py audit $root $Architecture
    if ($LASTEXITCODE -ne 0) { throw 'Balanced menu result binding failed' }
    Write-Host ("SMART_TEMPO_V3_PRODUCT_PREVIEW_NO_WRITE_{0}=PASS;CASES=42;OBSERVATIONS=43" -f $Architecture)
    Write-Host 'SMART_TEMPO_ORIGINAL_RELEASE_COMPARISON=NOT_RUN'
    return
  }
  # Route-only composite stimulus: no reference BPM/oracle or production
  # selector override. Require the ORIGINAL decoded Chill-CUE pipeline's
  # measured upper low-pulse winner to preempt the continuous-center rescue.
  $continuousRoot=Join-Path (Join-Path $root 'low-continuous-route') 'synthetic-oracle'
  python ./tools/generate_synthetic_low_continuous_route.py --output $continuousRoot
  if ($LASTEXITCODE -ne 0) { throw 'Low-continuous route fixture generation failed' }
  $continuousWav=Join-Path $continuousRoot 'low_continuous_overlay.wav'
  $continuousCue=Join-Path $continuousRoot 'low_continuous_overlay_chill.cue'
  if (Test-Path -LiteralPath $continuousCue) { throw 'Stale low-continuous route CUE' }
  [IO.File]::WriteAllLines($continuousCue,@(
    'REM GENRE "Chill"',
    'FILE "low_continuous_overlay.wav" WAVE',
    '  TRACK 01 AUDIO',
    '    INDEX 01 00:00:00'
  ),[Text.Encoding]::ASCII)
  Run-Case $installer $root $continuousCue @($continuousWav,$continuousCue) 1 `
    'SYNTHETIC_low_continuous_overlay_chill' -RequireLowUpperPreemptsContinuousCoverage
  # 96 BPM lies inside the continuous center window, but native evidence
  # confirms the original 95..125 upper-pulse pool preempts it. Preserve this
  # as a negative control; do not relabel the unreachable rescue as positive.
  $continuousUnreachedRoot=Join-Path (Join-Path $root 'low-continuous-unreached') 'synthetic-oracle'
  python ./tools/generate_synthetic_low_continuous_route.py --output $continuousUnreachedRoot --route unreached
  if ($LASTEXITCODE -ne 0) { throw 'Low-continuous unreached fixture generation failed' }
  $continuousUnreachedWav=Join-Path $continuousUnreachedRoot 'low_continuous_unreached.wav'
  $continuousUnreachedCue=Join-Path $continuousUnreachedRoot 'low_continuous_unreached_chill.cue'
  if (Test-Path -LiteralPath $continuousUnreachedCue) { throw 'Stale low-continuous unreached CUE' }
  [IO.File]::WriteAllLines($continuousUnreachedCue,@(
    'REM GENRE "Chill"',
    'FILE "low_continuous_unreached.wav" WAVE',
    '  TRACK 01 AUDIO',
    '    INDEX 01 00:00:00'
  ),[Text.Encoding]::ASCII)
  Run-Case $installer $root $continuousUnreachedCue @($continuousUnreachedWav,$continuousUnreachedCue) 1 `
    'SYNTHETIC_low_continuous_unreached_chill' -RequireLowContinuousUnreachedCoverage
  $continuousJitteredRoot=Join-Path (Join-Path $root 'low-continuous-jittered-unreached') 'synthetic-oracle'
  python ./tools/generate_synthetic_low_continuous_route.py --output $continuousJitteredRoot --route jittered_unreached
  if ($LASTEXITCODE -ne 0) { throw 'Low-continuous jittered-unreached WAV generation failed' }
  $continuousJitteredWav=Join-Path $continuousJitteredRoot 'low_continuous_jittered_unreached.wav'
  $continuousJitteredCue=Join-Path $continuousJitteredRoot 'low_continuous_jittered_unreached_chill.cue'
  if (Test-Path -LiteralPath $continuousJitteredCue) { throw 'Stale low-continuous jittered-unreached CUE' }
  [IO.File]::WriteAllLines($continuousJitteredCue,@(
    'REM GENRE "Chill"',
    'FILE "low_continuous_jittered_unreached.wav" WAVE',
    '  TRACK 01 AUDIO',
    '    INDEX 01 00:00:00'
  ),[Text.Encoding]::ASCII)
  Run-Case $installer $root $continuousJitteredCue @($continuousJitteredWav,$continuousJitteredCue) 1 `
    'SYNTHETIC_low_continuous_jittered_unreached_chill' -RequireLowContinuousJitteredUnreachedCoverage
  # One causal decoded-host Exact-Half probe uses two rational periods on a
  # shared 2:1 raster, with distinct energy and +/- 1/10 accents. Reuse the
  # exact PCM for matched and unmatched CUE outcomes. No BPM is passed to the
  # selector; these are waveform construction parameters only.
  $supplementalRoot=Join-Path (Join-Path $root 'supplemental-policy-route') 'synthetic-oracle'
  python ./tools/generate_synthetic_supplemental_policy_route.py --output $supplementalRoot
  if ($LASTEXITCODE -ne 0) { throw 'Supplemental Policy synthetic WAV generation failed' }
  $supplementalManifestPath=Join-Path $supplementalRoot 'manifest.json'
  $supplementalManifest=Get-Content -LiteralPath $supplementalManifestPath -Raw | ConvertFrom-Json
  if ($supplementalManifest.schema -cne 'supplemental_policy_route_probe_v1' -or
      $supplementalManifest.selection_oracle -ne $null -or
      $supplementalManifest.cases.Count -ne 1 -or
      $supplementalManifest.stimulus_parameters_are_not_bpm_observations -ne $true -or
      $supplementalManifest.cases[0].id -cne 'exact_half_2to1_rational_grid' -or
      $supplementalManifest.cases[0].duration_seconds -ne 24 -or
      $supplementalManifest.cases[0].fast_period_numerator_samples -ne 16000 -or
      $supplementalManifest.cases[0].slow_period_numerator_samples -ne 32000 -or
      $supplementalManifest.cases[0].period_denominator -ne 3 -or
      $supplementalManifest.cases[0].flank_accent_delta -ne 0.1) {
    throw 'Supplemental Policy manifest is not the fixed rational Exact-Half probe'
  }
  $supplementalGeneratorHash=(Get-FileHash -LiteralPath './tools/generate_synthetic_supplemental_policy_route.py' -Algorithm SHA256).Hash.ToLowerInvariant()
  $supplementalManifestHash=(Get-FileHash -LiteralPath $supplementalManifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
  Write-Host ('SUPPLEMENTAL_POLICY_GENERATOR_SHA256='+$supplementalGeneratorHash)
  Write-Host ('SUPPLEMENTAL_POLICY_MANIFEST_SHA256='+$supplementalManifestHash)
  foreach ($case in $supplementalManifest.cases) {
    $caseRoot=Join-Path (Join-Path $supplementalRoot $case.id) 'synthetic-oracle'
    $supplementalWav=Join-Path $caseRoot 'supplemental_policy_pair.wav'
    $supplementalChillCue=Join-Path $caseRoot 'supplemental_policy_chill.cue'
    if (-not (Test-Path -LiteralPath $supplementalWav -PathType Leaf) -or
        (Get-FileHash -LiteralPath $supplementalWav -Algorithm SHA256).Hash.ToLowerInvariant() -cne $case.wav_sha256) {
      throw ("Supplemental fixture hash mismatch: "+$case.id)
    }
    if (Test-Path -LiteralPath $supplementalChillCue) {
      throw ("Stale Supplemental Policy route CUE: "+$case.id)
    }
    [IO.File]::WriteAllLines($supplementalChillCue,@(
      'REM GENRE "Chill"',
      'FILE "supplemental_policy_pair.wav" WAVE',
      '  TRACK 01 AUDIO',
      '    INDEX 01 00:00:00'
    ),[Text.Encoding]::ASCII)
    Write-Host ("SUPPLEMENTAL_POLICY_NATIVE_CASE={0};SHA256={1};SEED={2}" -f `
      $case.id,$case.wav_sha256,$case.seed)
    # Run the same decoded PCM through the unmatched negative CUE first, so
    # its original-host source-identity/no-readmission control remains
    # observable even when the matched positive gate correctly fails.
    $supplementalUnmatchedCue=Join-Path $caseRoot 'supplemental_policy_unmatched.cue'
    if (Test-Path -LiteralPath $supplementalUnmatchedCue) {
      throw 'Stale Supplemental Policy negative route CUE'
    }
    [IO.File]::WriteAllLines($supplementalUnmatchedCue,@(
      'REM GENRE "Acapella"',
      'FILE "supplemental_policy_pair.wav" WAVE',
      '  TRACK 01 AUDIO',
      '    INDEX 01 00:00:00'
    ),[Text.Encoding]::ASCII)
    Run-Case $installer $root $supplementalUnmatchedCue @($supplementalWav,$supplementalUnmatchedCue) 1 `
      'SYNTHETIC_supplemental_policy_unmatched' -RequireDecodedPolicySourceIdentity -RequireNoSupplementalPolicyReadmission
    Run-Case $installer $root $supplementalChillCue @($supplementalWav,$supplementalChillCue) 1 `
      ('SYNTHETIC_supplemental_policy_'+$case.id) -RequireSupplementalPolicyReadmission
  }
  # Coverage-only original WAV/CUE route, never a single-BPM accuracy case.
  # Four independent 45s pulse families challenge alias-family saturation.
  # Productive Primary is always called on the 40..220 rail (center 130),
  # regardless of the route's soft BPM prior. Hardcore alone therefore
  # cannot invoke RAW. A matched Chill route plus Acapella source context
  # reaches the existing sparse_or_acapella RAW selector without any override.
  $rawRoot=Join-Path (Join-Path $root 'raw-host-multitempo') 'synthetic-oracle'
  python ./tools/generate_synthetic_raw_route.py --output $rawRoot
  if ($LASTEXITCODE -ne 0) { throw 'Raw-host synthetic WAV generation failed' }
  $rawWav=Join-Path $rawRoot 'raw_route_multitempo.wav'
  $rawCue=Join-Path $rawRoot 'raw_route_multitempo_chill_acapella.cue'
  if (Test-Path -LiteralPath $rawCue) { throw 'Stale raw-host route CUE' }
  [IO.File]::WriteAllLines($rawCue,@(
    'REM GENRE "Chill; Acapella"',
    'FILE "raw_route_multitempo.wav" WAVE',
    '  TRACK 01 AUDIO',
    '    INDEX 01 00:00:00'
  ),[Text.Encoding]::ASCII)
  Run-Case $installer $root $rawCue @($rawWav,$rawCue) 1 `
    'SYNTHETIC_raw_route_multitempo_chill_acapella' -RequireRawSelectorCoverage
  # Same generated WAV, independent default genre-only controls. Both
  # must remain outside RAW; a genre prior is not an Acapella witness.
  foreach ($control in @(
    @{ Name='raw_route_multitempo_hardcore.cue'; Genre='Hardcore' },
    @{ Name='raw_route_multitempo_acapella_unmatched.cue'; Genre='Acapella' }
  )) {
    $negativeCue=Join-Path $rawRoot $control.Name
    if (Test-Path -LiteralPath $negativeCue) { throw 'Stale negative route CUE' }
    [IO.File]::WriteAllLines($negativeCue,@(
      ('REM GENRE "'+$control.Genre+'"'),
      'FILE "raw_route_multitempo.wav" WAVE',
      '  TRACK 01 AUDIO',
      '    INDEX 01 00:00:00'
    ),[Text.Encoding]::ASCII)
    Run-Case $installer $root $negativeCue @($rawWav,$negativeCue) 1 `
      ('SYNTHETIC_raw_route_multitempo_'+$control.Genre.ToLowerInvariant()) -RequireNoRawSelectorCoverage
  }
  # Independent decoded positive, with the same routing and production sampler
  # as the multitempo RAW control above. Only the PCM content differs.
  $readmissionRoot=Join-Path (Join-Path $root 'raw-host-readmission') 'synthetic-oracle'
  python ./tools/generate_synthetic_raw_route.py --output $readmissionRoot --readmission
  if ($LASTEXITCODE -ne 0) { throw 'RAW readmission WAV generation failed' }
  $readmissionWav=Join-Path $readmissionRoot 'raw_route_readmission.wav'
  $readmissionCue=Join-Path $readmissionRoot 'raw_route_readmission_chill_acapella.cue'
  [IO.File]::WriteAllLines($readmissionCue,@(
    'REM GENRE "Chill; Acapella"',
    'FILE "raw_route_readmission.wav" WAVE',
    '  TRACK 01 AUDIO',
    '    INDEX 01 00:00:00'
  ),[Text.Encoding]::ASCII)
  Run-Case $installer $root $readmissionCue @($readmissionWav,$readmissionCue) 1 `
    'SYNTHETIC_raw_route_readmission' -RequireRawSelectorCoverage -RequireRawReadmission
  # Prospectively frozen six-case synthetic generalization set. Same original
  # foobar host and candidate boards, no production Selector/Policy mutation.
  foreach ($caseId in $script:prospectiveCases) {
    $syntheticRoot=Join-Path (Join-Path $root ('prospective-'+$caseId)) 'synthetic-oracle'
    python ./tools/generate_synthetic_bpm_reference.py --output $syntheticRoot --case $caseId
    if ($LASTEXITCODE -ne 0) { throw "Prospective synthetic WAV creation failed: $caseId" }
    $reference=Join-Path $syntheticRoot 'reference.json'
    $wavFile=Join-Path $syntheticRoot ($caseId+'.wav')
    Run-Case $installer $root $wavFile @($wavFile,$reference) 1 ('SYNTHETIC_'+$caseId)
  }
  # CI-only bounded numeric report; consumed again by cross-architecture gate.
  $pilotReport=Join-Path $env:RUNNER_TEMP ("smart-tempo-b-pilot-"+$Architecture+".json")
  if (Test-Path -LiteralPath $pilotReport) { throw 'Stale pilot report' }
  $sourceSha=((& git rev-parse HEAD) | Out-String).Trim().ToLowerInvariant()
  $payload=[ordered]@{
    schema='smart_tempo_b_pilot_cohort_v1'
    architecture=$Architecture
    source_sha=$sourceSha
    cases=@($script:pilotEvidence.ToArray())
  }
  [IO.File]::WriteAllText($pilotReport,($payload | ConvertTo-Json -Depth 8 -Compress),
                          [Text.UTF8Encoding]::new($false))
  python ./tools/audit_smart_tempo_b_pilot_cohort.py --expected-source-sha $sourceSha --report $pilotReport --single-architecture
  if ($LASTEXITCODE -ne 0) { throw 'Original-host B-pilot cohort integrity failed' }
  $prospectiveReport=Join-Path $env:RUNNER_TEMP ("smart-tempo-b-prospective-"+$Architecture+".json")
  if (Test-Path -LiteralPath $prospectiveReport) { throw 'Stale prospective report' }
  $prospectivePayload=[ordered]@{
    schema='smart_tempo_b_prospective_ablation_v1'
    architecture=$Architecture
    source_sha=$sourceSha
    cases=@($script:prospectiveEvidence.ToArray())
  }
  [IO.File]::WriteAllText($prospectiveReport,($prospectivePayload | ConvertTo-Json -Depth 8 -Compress),
                          [Text.UTF8Encoding]::new($false))
  python ./tools/audit_smart_tempo_b_prospective_ablations.py --expected-source-sha $sourceSha --report $prospectiveReport --single-architecture
  if ($LASTEXITCODE -ne 0) { throw 'Original-host prospective Selector/Policy evidence incomplete' }
  # Separate backwards-compatible resource report: v1 pilot and
  # prospective cohort schemas and consumers remain unchanged.
  $resourceReport=Join-Path $env:RUNNER_TEMP ("smart-tempo-b-resources-"+$Architecture+".json")
  if (Test-Path -LiteralPath $resourceReport) { throw 'Stale resource report' }
  $resourcePayload=[ordered]@{
    schema='smart_tempo_b_original_host_resources_v1'
    architecture=$Architecture
    source_sha=$sourceSha
    cases=@($script:resourceEvidence.ToArray())
  }
  [IO.File]::WriteAllText($resourceReport,($resourcePayload | ConvertTo-Json -Depth 6 -Compress),[Text.UTF8Encoding]::new($false))
  python ./tools/audit_smart_tempo_b_resources.py --report $resourceReport --expected-source-sha $sourceSha --architecture $Architecture
  if ($LASTEXITCODE -ne 0) { throw 'Native per-case process resource report failed' }
  python ./tools/audit_smart_tempo_b_resources.py --self-test
  if ($LASTEXITCODE -ne 0) { throw 'Native resource mutation regression failed' }
  Write-Host ("SMART_TEMPO_DIAGNOSTIC_RUNTIME_{0}=PASS" -f $Architecture)
} finally { if (Test-Path $root) { Remove-Item $root -Recurse -Force -ErrorAction SilentlyContinue } }
