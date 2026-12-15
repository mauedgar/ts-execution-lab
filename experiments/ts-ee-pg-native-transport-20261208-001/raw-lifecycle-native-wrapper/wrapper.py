#!/usr/bin/env python3
"""Inert prospective T1 entrypoint; exact owner binding required before any effect."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import stat
import subprocess
import sys

ATTEMPT = 'ATTENDANCE-C010-T1-HOSTED-A003'
SOURCE_COMMIT = '7a3a21994be7998d1e2ec19ada10d32c587dc0fc'
SOURCE_TREE = '22ae33d86b1c5adfb26c9f02392a25fa9989325e'
RUNNER_SHA256 = '8da49951717cba0ce9f14debd06f82799f0e2e0a4edb72a7a0dd6f655992523a'
RAW_SHA256 = '984ea5c65577016b904f977c0a3f7d2ec5db539f02f73f6ac8fb8dc1ddfc8c45'
CHECKS_SHA256 = 'ddfe552168b0147aa89fb170815f24a16804fd70aa294603b307043539b92b43'
WORKFLOW_REF = 'mauedgar/ts-execution-lab/.github/workflows/ts-ee-pg-t1-raw-lifecycle-native-a003-20261215.yml@refs/heads/experiment/ts-ee-pg-transport-preflight-20261208-001'
EXPECTED_REPO = 'mauedgar/ts-execution-lab'


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def identity(path):
    s = path.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid(), 'CONFIG_OWNER')
    return (s.st_dev, s.st_ino, s.st_uid)


def absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def cleanup_config(path, recorded):
    if absent(path):
        return
    need(recorded is not None and identity(path) == recorded, 'CONFIG_OWNER_UNPROVEN')
    shutil.rmtree(path)
    need(absent(path), 'CONFIG_RESIDUAL')


def joined_child_group_absent(child):
    # wait(0) observes/reaps the same Popen only; it cannot launch or terminate.
    rc=child.wait(timeout=0)
    need(isinstance(rc,int) and child.returncode==rc and type(child.pid) is int and child.pid>1,
         'NATIVE_CHILD_JOIN_UNPROVEN')
    try:
        os.killpg(child.pid,0)
    except ProcessLookupError:
        return rc
    # A live group or any unclassified lookup failure denies config release.
    raise RuntimeError('NATIVE_CHILD_GROUP_PRESENT')


def emit(kind, **fields):
    print(json.dumps({'kind':kind, 'attempt':ATTEMPT,
                      'run_id':os.environ.get('GITHUB_RUN_ID'), 'run_attempt':os.environ.get('GITHUB_RUN_ATTEMPT'),
                      **fields}, sort_keys=True), flush=True)


def validate_binding():
    need(all(v != 'UNBOUND' for v in (ATTEMPT,SOURCE_COMMIT,SOURCE_TREE,RUNNER_SHA256,RAW_SHA256,CHECKS_SHA256,WORKFLOW_REF)), 'NATIVE_ADMISSION_UNBOUND')
    need(re.fullmatch(r'ATTENDANCE-C010-T1-HOSTED-A[0-9]{3}',ATTEMPT) is not None and
         ATTEMPT not in ('ATTENDANCE-C010-T1-HOSTED-A001','ATTENDANCE-C010-T1-HOSTED-A002'), 'HISTORICAL_ATTEMPT_DENIED')
    need(re.fullmatch(r'[A-Za-z0-9-]{1,48}',ATTEMPT) is not None, 'ATTEMPT_ID')
    need(re.fullmatch(r'[0-9a-f]{40}',SOURCE_COMMIT) is not None, 'SOURCE_COMMIT')
    need(re.fullmatch(r'[0-9a-f]{64}',RUNNER_SHA256) is not None, 'RUNNER_HASH')
    need(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and
         os.environ.get('GITHUB_REPOSITORY')==EXPECTED_REPO and os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and
         os.environ.get('GITHUB_WORKFLOW_REF')==WORKFLOW_REF and os.environ.get('GITHUB_EVENT_NAME')=='push' and
         os.environ.get('RUNNER_OS')=='Linux' and os.environ.get('RUNNER_ARCH')=='X64' and
         os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted', 'NATIVE_OWNER_BINDING')
    run=os.environ.get('GITHUB_RUN_ID','')
    need(re.fullmatch(r'\d+',run) is not None, 'RUN_ID')
    # The future wrapper is checked out separately from the frozen source tree,
    # so its SOURCE_COMMIT pin does not refer to its own containing commit.
    workspace=pathlib.Path(os.environ.get('GITHUB_WORKSPACE',''))
    need(workspace.is_absolute() and workspace.resolve(strict=True)==workspace and workspace.is_dir(),'WORKSPACE_IDENTITY')
    checkout=workspace/'t1-source'
    need(checkout.resolve(strict=True)==checkout and checkout.is_dir(),'SOURCE_CHECKOUT_IDENTITY')
    need(subprocess.check_output(['git','-c','safe.directory='+str(checkout),'-C',str(checkout),'rev-parse','HEAD'],text=True,timeout=5).strip()==SOURCE_COMMIT,'SOURCE_HEAD')
    need(subprocess.check_output(['git','-c','safe.directory='+str(checkout),'-C',str(checkout),'rev-parse','HEAD^{tree}'],text=True,timeout=5).strip()==SOURCE_TREE,'SOURCE_TREE')
    root=checkout/'experiments/ts-ee-pg-native-transport-20261208-001/raw-lifecycle-residual-source'
    need(root.resolve(strict=True)==root and root.is_dir(),'SOURCE_DIRECTORY_IDENTITY')
    need({p.name for p in root.iterdir()}=={'runner_source_only.py','checks.py','raw_cleanup.py'},'SOURCE_DIRECTORY_WRITE_SET')
    runner=root/'runner_source_only.py'; checks=root/'checks.py'; raw=root/'raw_cleanup.py'
    for p,h in ((runner,RUNNER_SHA256),(checks,CHECKS_SHA256),(raw,RAW_SHA256)):
        s=p.lstat()
        need(stat.S_ISREG(s.st_mode) and hashlib.sha256(p.read_bytes()).hexdigest()==h,'SOURCE_FILE_IDENTITY')
        compile(p.read_bytes(),str(p),'exec')
    temp=pathlib.Path(os.environ.get('RUNNER_TEMP',''))
    need(temp.is_absolute() and temp.resolve(strict=True)==temp and temp.is_dir(),'RUNNER_TEMP_IDENTITY')
    path=temp/('attendance-t1-anonymous-'+run)
    need(absent(path),'CONFIG_COLLISION')
    return runner,path


def main():
    # No creation, import of runner, or privilege effects before exact binding.
    try:
        runner,config=validate_binding()
    except BaseException as e:
        emit('WRAPPER_TERMINAL',status='BLOCKED_PRECONDITION',reason=str(e),config_effect='NONE',native_effect='NONE',Product_effect='NONE')
        return 2
    recorded=None
    config_effect='UNKNOWN'
    native_effect='NONE'
    native_status=None
    child=None
    launch_intent=False
    joined=False
    failure=None
    cleanup_error=None
    config_retained=False
    config_absent=None
    # The child owns fixture reconciliation; wrapper owns only its config root.
    # Do not turn a missing child terminal receipt into an absence claim.
    interrupted=[]
    def observe_signal(sig, frame):
        interrupted.append(sig)
    old_term=signal.signal(signal.SIGTERM,observe_signal)
    old_int=signal.signal(signal.SIGINT,observe_signal)
    try:
        emit('CONFIG_CREATE_INTENT',name=config.name)
        config.mkdir(mode=0o700,exist_ok=False)
        recorded=identity(config)
        need(not any(config.iterdir()),'CONFIG_NOT_EMPTY')
        config_effect='CONFIRMED'
        need(not interrupted,'INTERRUPTED_BEFORE_CHILD')
        keys=('GITHUB_ACTIONS','GITHUB_REPOSITORY','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','RUNNER_OS','RUNNER_ARCH')
        env={k:os.environ[k] for k in keys}
        env.update(PATH='/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',HOME='/root',LC_ALL='C.UTF-8',PYTHONDONTWRITEBYTECODE='1',DOCKER_CONFIG=str(config))
        env['T1_BOUND_ATTEMPT']=ATTEMPT
        # Direct script imports only its pinned sibling checks.py and raw_cleanup.py;
        # the owner workflow must freeze the containing directory and sanitize the environment.
        native_effect='UNKNOWN'
        launch_intent=True
        emit('NATIVE_CHILD_INTENT',source_sha256=RUNNER_SHA256,raw_sha256=RAW_SHA256,
             checks_sha256=CHECKS_SHA256,source_commit=SOURCE_COMMIT,source_tree=SOURCE_TREE,
             namespace=os.readlink('/proc/self/ns/net'))
        child=subprocess.Popen([sys.executable,'-B',str(runner)],cwd=str(runner.parent),env=env,
                               start_new_session=True)
        p=child
        # Join original child; on signal request its own bounded SIGTERM cleanup,
        # never start another child or guess fixture IDs.
        import time
        end=time.monotonic()+540
        term_sent=False
        while p.poll() is None:
            if interrupted or time.monotonic()>=end:
                if not term_sent:
                    p.terminate()
                    term_sent=True
                    end=time.monotonic()+30
                elif time.monotonic()>=end:
                    p.kill()
                    p.wait(timeout=5)
                    raise RuntimeError('NATIVE_CHILD_JOIN_TIMEOUT')
            try:p.wait(timeout=1)
            except subprocess.TimeoutExpired:pass
        native_status=joined_child_group_absent(p)
        joined=True
        native_effect='CHILD_EXIT_AND_GROUP_ABSENCE_OBSERVED'
        if term_sent or interrupted:
            raise RuntimeError('INTERRUPTED_NATIVE_CHILD')
        need(native_status==0,'NATIVE_CHILD_NONZERO')
    except BaseException as e:
        failure=str(e)
    finally:
        # If observation/termination failed, perform at most one bounded
        # same-child terminal observation. Never launch or signal another child.
        if launch_intent and not joined and child is not None:
            try:
                native_status=joined_child_group_absent(child)
                joined=True
                native_effect='CHILD_EXIT_AND_GROUP_ABSENCE_OBSERVED'
            except BaseException as e:
                cleanup_error='CHILD_RECONCILIATION_UNKNOWN:'+str(e)
        if not launch_intent or joined:
            try:
                cleanup_config(config,recorded)
                config_absent=absent(config)
                need(config_absent,'CONFIG_RESIDUAL')
            except BaseException as e:
                cleanup_error=str(e)
        else:
            # Even an observed absent path cannot prove a live/unknown child's
            # dependency is safe to release. Preserve exact path and ownership.
            config_retained=True
            cleanup_error=cleanup_error or 'CHILD_LAUNCH_OR_JOIN_UNKNOWN'
            emit('CONFIG_RETAINED',path=str(config),recorded_identity=recorded,
                 launch_intent=launch_intent,child_pid=child.pid if child is not None else None)
        signal.signal(signal.SIGTERM,old_term)
        signal.signal(signal.SIGINT,old_int)
    # A wrapper PASS is never sufficient for native T1 PASS: Control must join
    # the exact child TERMINAL, all required native markers, and provider status.
    cleanup_ok=cleanup_error is None and config_absent is True and (not launch_intent or joined)
    status='WRAPPER_PASS_REQUIRES_CHILD_RECEIPT' if not failure and cleanup_ok and not interrupted else 'STOP_RECONCILE_UNKNOWN'
    emit('WRAPPER_TERMINAL',status=status,reason=failure,config_effect=config_effect,config_absent=config_absent,
         config_retained=config_retained,config_path=str(config),config_identity=recorded,
         child_launch_intent=launch_intent,child_joined_group_absent=joined,
         config_cleanup_error=cleanup_error,native_effect=native_effect,native_exit=native_status,Product_effect='NONE')
    return 0 if status=='WRAPPER_PASS_REQUIRES_CHILD_RECEIPT' else 1


if __name__=='__main__':
    sys.exit(main())
