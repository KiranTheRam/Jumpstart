import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass


@dataclass
class DiagnosticCheck:
    name: str
    ok: bool
    detail: str


@dataclass
class DiagnosticSummary:
    checks: list[DiagnosticCheck]

    @property
    def passed(self):
        return sum(1 for check in self.checks if check.ok)

    @property
    def failed(self):
        return sum(1 for check in self.checks if not check.ok)


class DiagnosticsRunner:
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger

    def _record(self, checks, name, ok, detail):
        checks.append(DiagnosticCheck(name=name, ok=ok, detail=detail))
        level = self.logger.info if ok else self.logger.warning
        level("Diagnostic %s: %s", name, detail)

    def _resolve_binary(self, binary_name):
        if os.path.sep in binary_name:
            return binary_name if os.path.exists(binary_name) else None
        return shutil.which(binary_name)

    def _run_remote_check(self):
        remote_target = f"{self.config.remote_user}@{self.config.remote_host}"
        command = [
            "ssh",
            remote_target,
            f"mkdir -p {shlex.quote(self.config.base_remote_dir)} && test -w {shlex.quote(self.config.base_remote_dir)}",
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "remote access check failed"
            return False, detail
        return True, f"remote base directory is writable: {self.config.base_remote_dir}"

    def run(self):
        checks = []
        mloader_path = self._resolve_binary(self.config.mloader_bin)
        self._record(
            checks,
            "mloader",
            bool(mloader_path),
            f"found at {mloader_path}" if mloader_path else f"not found: {self.config.mloader_bin}",
        )

        ssh_path = self._resolve_binary("ssh")
        self._record(checks, "ssh", bool(ssh_path), f"found at {ssh_path}" if ssh_path else "ssh not found in PATH")

        rsync_path = self._resolve_binary("rsync")
        self._record(
            checks,
            "rsync",
            bool(rsync_path),
            f"found at {rsync_path}" if rsync_path else "rsync not found in PATH",
        )

        missing = []
        if not self.config.remote_host:
            missing.append("REMOTE_HOST")
        if not self.config.remote_user:
            missing.append("REMOTE_USER")
        if not self.config.base_remote_dir:
            missing.append("BASE_REMOTE_DIR")
        self._record(
            checks,
            "config",
            not missing,
            "required remote config present" if not missing else f"missing: {', '.join(missing)}",
        )

        try:
            os.makedirs(self.config.download_dir, exist_ok=True)
            writable = os.access(self.config.download_dir, os.W_OK)
            self._record(
                checks,
                "download_dir",
                writable,
                f"writable: {self.config.download_dir}" if writable else f"not writable: {self.config.download_dir}",
            )
        except OSError as exc:
            self._record(checks, "download_dir", False, str(exc))

        remote_ready = bool(ssh_path and not missing)
        if remote_ready:
            ok, detail = self._run_remote_check()
            self._record(checks, "remote_dir", ok, detail)
        else:
            self._record(checks, "remote_dir", False, "skipped because ssh or remote config is unavailable")

        return DiagnosticSummary(checks=checks)
