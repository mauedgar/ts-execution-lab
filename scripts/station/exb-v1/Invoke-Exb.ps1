# TS-EXB/1 Windows ingress adapter. Existing MAT-XFORM v1 kit remains unchanged.
# External Control pins this script, pwsh, host and exclusive writer before invocation.
[CmdletBinding()]
param(
 [Parameter(Mandatory)][ValidateSet('Reserve','Materialize')][string]$Mode,
 [Parameter(Mandatory)][string]$Root,[Parameter(Mandatory)][string]$Attempt,
 [Parameter(Mandatory)][int]$EnvelopeBytes,[Parameter(Mandatory)][string]$EnvelopeSha256,
 [Parameter(Mandatory)][string]$GrantSha256,[Parameter(Mandatory)][string]$RootAclSha256,
 [Parameter(Mandatory)][string]$ManifestSha256,[Parameter(Mandatory)][string]$NodeSha256,
 [Parameter(Mandatory)][string]$EntrySha256,[Parameter(Mandatory)][string]$GuardSha256,
 [Parameter(Mandatory)][string]$FrameSha256,[Parameter(Mandatory)][string]$PwshSha256)
$ErrorActionPreference='Stop';Set-StrictMode -Version Latest
$phase='PREFLIGHT';$reservationEffect='NONE';$ingressEffect='NONE';$materializationEffect='NONE';$native=$null
function Digest([string]$p){(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()}
function Same([string]$a,[string]$b){[string]::Equals($a,$b,[StringComparison]::Ordinal)}
function Assert-Path([string]$p,[bool]$directory){
 $a=[IO.File]::GetAttributes($p)
 if(($a -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or ((($a -band [IO.FileAttributes]::Directory) -ne 0) -ne $directory)){throw 'UNSAFE_OBJECT'}
}
# Same trust premise as the admitted station guard: stable parent and exclusive trusted principal.
$self=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$trusted=@($self,'S-1-5-18','S-1-5-32-544')
$writeMask=[Security.AccessControl.FileSystemRights]::WriteData -bor [Security.AccessControl.FileSystemRights]::AppendData -bor [Security.AccessControl.FileSystemRights]::WriteAttributes -bor [Security.AccessControl.FileSystemRights]::WriteExtendedAttributes -bor [Security.AccessControl.FileSystemRights]::Delete -bor [Security.AccessControl.FileSystemRights]::DeleteSubdirectoriesAndFiles -bor [Security.AccessControl.FileSystemRights]::ChangePermissions -bor [Security.AccessControl.FileSystemRights]::TakeOwnership
function Assert-Acl([string]$p){
 $acl=Get-Acl -LiteralPath $p
 $raw=[Security.AccessControl.RawSecurityDescriptor]::new($acl.GetSecurityDescriptorBinaryForm(),0)
 if($null -eq $raw.DiscretionaryAcl -or $trusted -notcontains $raw.Owner.Value){throw 'UNTRUSTED_OWNER_OR_DACL'}
 foreach($rule in $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])){
  if($rule.AccessControlType -eq [Security.AccessControl.AccessControlType]::Allow -and ($rule.FileSystemRights -band $writeMask) -ne 0 -and $trusted -notcontains $rule.IdentityReference.Value){throw 'UNTRUSTED_WRITE_ACL'}
 }
 return $acl
}
function Assert-Pin([string]$p,[string]$h){Assert-Path $p $false;$null=Assert-Acl $p;if(-not (Same (Digest $p) $h)){throw 'FILE_PIN'}}
function Absent([string]$p){try{$null=[IO.File]::GetAttributes($p);return $false}catch [IO.FileNotFoundException]{return $true}catch [IO.DirectoryNotFoundException]{throw 'PARENT_MISSING'}}
function Emit([string]$status,[string]$reason){
 $effect=if(@($reservationEffect,$ingressEffect,$materializationEffect) -contains 'UNKNOWN'){'UNKNOWN'}elseif(@($reservationEffect,$ingressEffect,$materializationEffect) -contains 'CONFIRMED'){'CONFIRMED'}else{'NONE'}
 [Console]::WriteLine(([ordered]@{schema='ts-ee/exb-terminal/v1';attempt=$Attempt;mode=$Mode;phase=$phase;status=$status;effect=$effect;reservation_effect=$reservationEffect;ingress_effect=$ingressEffect;materialization_effect=$materializationEffect;envelope_sha256=$EnvelopeSha256;grant_sha256=$GrantSha256;native=$native;reason=$reason;Product_effect='NONE'}|ConvertTo-Json -Compress -Depth 8))
}
function Read-Record([object[]]$lines){
 if($lines.Count -ne 1 -or $lines[0] -isnot [string] -or $lines[0].Length -gt 16384){throw 'AMBIGUOUS_CHILD_TERMINAL'}
 return ($lines[0]|ConvertFrom-Json -AsHashtable)
}
try{
 if(-not $IsWindows -or $Attempt -cnotmatch '\A[A-Za-z0-9_-]{1,96}\z' -or $Root -cnotmatch '^[A-Za-z]:\\' -or -not (Same ([IO.Path]::GetFullPath($Root)) $Root)){throw 'ARGUMENTS'}
 if($EnvelopeBytes -lt 1 -or $EnvelopeBytes -gt 98432){throw 'OUTER_LIMIT'}
 foreach($h in @($EnvelopeSha256,$GrantSha256,$RootAclSha256,$ManifestSha256,$NodeSha256,$EntrySha256,$GuardSha256,$FrameSha256,$PwshSha256)){if($h -cnotmatch '\A[a-f0-9]{64}\z'){throw 'HASH_ARGUMENT'}}
 $p=$Root;while($p){Assert-Path $p $true;$next=[IO.Path]::GetDirectoryName($p);if($next -eq $p){break};$p=$next}
 $acl=Assert-Acl $Root;if(-not $acl.AreAccessRulesProtected){throw 'ROOT_DACL_NOT_PROTECTED'}
 $sddl=$acl.GetSecurityDescriptorSddlForm([Security.AccessControl.AccessControlSections]::Owner -bor [Security.AccessControl.AccessControlSections]::Group -bor [Security.AccessControl.AccessControlSections]::Access)
 $aclHash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($sddl))).ToLowerInvariant()
 if(-not (Same $aclHash $RootAclSha256)){throw 'ROOT_ACL_PIN'}
 $inbox=Join-Path $Root 'inbox';$runs=Join-Path $Root 'runs';$exb=Join-Path $Root 'exb-v1';$install=Join-Path $Root 'install';$runtime=Join-Path $Root 'runtime'
 foreach($p in @($inbox,$runs,$exb,$install,$runtime)){Assert-Path $p $true;$null=Assert-Acl $p}
 $frame=Join-Path $exb 'frame.mjs';$entry=Join-Path $install 'Invoke-Guard.ps1';$guard=Join-Path $install 'guard.mjs';$node=Join-Path $runtime 'node.exe';$pwsh=[Environment]::ProcessPath
 if(-not (Same $PSCommandPath (Join-Path $exb 'Invoke-Exb.ps1'))){throw 'ADAPTER_PATH'}
 $null=Assert-Acl $PSCommandPath;Assert-Path $PSCommandPath $false
 foreach($pin in @(@($frame,$FrameSha256),@($entry,$EntrySha256),@($guard,$GuardSha256),@($node,$NodeSha256),@((Join-Path $Root 'manifest.json'),$ManifestSha256))){Assert-Pin $pin[0] $pin[1]}
 if(-not (Same (Digest $pwsh) $PwshSha256)){throw 'PWSH_PIN'}
 $base=Join-Path $inbox $Attempt;$target=$base+'.exb.txt';$reservation=$base+'.exb.reserve.json';$intent=$base+'.exb.intent.json';$gp=$base+'.grant.json';$cp=$base+'.txt'
 # The existing v1 guard also checks its exact staging directory. Here deny any attempt-prefixed output.
 $prefix=$Attempt+'.';foreach($p in [IO.Directory]::EnumerateFileSystemEntries($runs)){if([IO.Path]::GetFileName($p).StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){throw 'RUN_OCCUPIED'}}
 foreach($p in @($intent,$gp,$cp)){if(-not (Absent $p)){throw 'INGRESS_OCCUPIED'}}
 $record=[ordered]@{schema='ts-ee/exb-reservation/v1';root=$Root;attempt=$Attempt;target=$target;bytes=$EnvelopeBytes;outer_sha256=$EnvelopeSha256;grant_sha256=$GrantSha256;root_acl_sha256=$RootAclSha256;manifest_sha256=$ManifestSha256;node_sha256=$NodeSha256;entry_sha256=$EntrySha256;guard_sha256=$GuardSha256;frame_sha256=$FrameSha256;pwsh_sha256=$PwshSha256}
 $recordBytes=[Text.Encoding]::UTF8.GetBytes(($record|ConvertTo-Json -Compress))
 if(Same $Mode 'Reserve'){
  if(-not (Absent $target) -or -not (Absent $reservation)){throw 'RESERVATION_OCCUPIED'}
  $phase='RESERVE';$reservationEffect='UNKNOWN'
  $f=[IO.FileStream]::new($reservation,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  try{$f.Write($recordBytes,0,$recordBytes.Length);$f.Flush($true)}finally{$f.Dispose()}
  Assert-Path $reservation $false;$null=Assert-Acl $reservation
  if(-not (Absent $target) -or -not (Same ([Convert]::ToHexString([IO.File]::ReadAllBytes($reservation))) ([Convert]::ToHexString($recordBytes)))){throw 'RESERVATION_POSTCONDITION'}
  $reservationEffect='CONFIRMED';$native=$record;Emit 'RESERVED' '';exit 0
 }
 Assert-Path $reservation $false;$null=Assert-Acl $reservation
 if(([IO.FileInfo]::new($reservation)).Length -ne $recordBytes.Length -or -not (Same ([Convert]::ToHexString([IO.File]::ReadAllBytes($reservation))) ([Convert]::ToHexString($recordBytes)))){throw 'RESERVATION_PIN'}
 Assert-Path $target $false;$null=Assert-Acl $target
 if(([IO.FileInfo]::new($target)).Length -ne $EnvelopeBytes -or -not (Same (Digest $target) $EnvelopeSha256)){throw 'OUTER_PIN'}
 # No caller NODE_* environment or arbitrary native script is accepted.
 Get-ChildItem Env: | Where-Object {$_.Name.StartsWith('NODE_',[StringComparison]::OrdinalIgnoreCase)} | ForEach-Object {Remove-Item -LiteralPath ('Env:'+$_.Name)}
 $phase='INGRESS';$ingressEffect='UNKNOWN'
 $lines=@(& $node $frame ingress $inbox $Attempt $EnvelopeBytes $EnvelopeSha256 $GrantSha256 2>&1);$code=$LASTEXITCODE
 $r=Read-Record $lines
 if(-not (Same $r.attempt $Attempt) -or -not (Same $r.Product_effect 'NONE')){throw 'INGRESS_TERMINAL_IDENTITY'}
 if($code -ne 0){if((Same $r.status 'BLOCKED_PRECONDITION') -and (Same $r.effect 'NONE')){$ingressEffect='NONE';$native=$r;Emit 'BLOCKED_PRECONDITION' $r.reason;exit 1};throw 'INGRESS_TERMINAL_UNAVAILABLE'}
 if(-not (Same $r.status 'INGRESS_CONFIRMED') -or -not (Same $r.effect 'CONFIRMED') -or -not (Same $r.outer_sha256 $EnvelopeSha256) -or -not (Same $r.grant_sha256 $GrantSha256)){throw 'INGRESS_TERMINAL_CONTRADICTION'}
 Assert-Pin $gp $GrantSha256;Assert-Pin $cp $r.carrier_sha256
 $ingressEffect='CONFIRMED';$native=$r
 # Materialization retains all original v1 guard checks, including installed inventory and closed output set.
 $phase='MATERIALIZE';$materializationEffect='UNKNOWN'
 $lines=@(& $pwsh -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $entry -Root $Root -Attempt $Attempt -GrantSha256 $GrantSha256 -Node $node -NodeSha256 $NodeSha256 -GuardSha256 $GuardSha256 2>&1);$code=$LASTEXITCODE
 $g=Read-Record $lines
 if(-not (Same $g.schema 'ts-ee/mat-xform-station-terminal/v1') -or -not (Same $g.attempt $Attempt) -or -not (Same $g.Product_effect 'NONE')){throw 'GUARD_IDENTITY'}
 $native=$g
 if($code -eq 0 -and (Same $g.status 'PASS') -and (Same $g.effect 'CONFIRMED') -and (Same $g.grant_sha256 $GrantSha256) -and (Same $g.carrier_sha256 $r.carrier_sha256)){
  $materializationEffect='CONFIRMED';$phase='TERMINAL';Emit 'PASS' '';exit 0
 }
 if($code -eq 1 -and (Same $g.status 'BLOCKED_PRECONDITION') -and (Same $g.effect 'NONE')){$materializationEffect='NONE';Emit 'MATERIALIZATION_BLOCKED_INGRESS_CONFIRMED' $g.reason;exit 1}
 throw 'GUARD_TERMINAL_UNAVAILABLE'
}catch{Emit 'STOP_RECONCILE' $_.Exception.Message;exit 1}
