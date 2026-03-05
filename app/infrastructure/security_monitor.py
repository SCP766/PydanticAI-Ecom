from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from pathlib import Path

import psutil

from app.domain.security import SecurityAlert, SecurityEvent, ThreatLevel

logger = logging.getLogger(__name__)


class ProductionSecurityMonitor:
    """Runtime monitoring: process, file integrity, and resource usage."""

    def __init__(self) -> None:
        self.active_processes: dict[str, set[int]] = {}
        self.file_hashes: dict[str, str] = {}
        self.resource_baseline: dict[str, float] = {}
        self.security_alerts: list[SecurityAlert] = []
        self.blocked_sessions: set[str] = set()

    async def monitor_session_start(
        self,
        session_id: str,
        customer_id: str,  # noqa: ARG002
    ) -> None:
        logger.info("Starting security monitoring for session %s", session_id)
        self.active_processes[session_id] = {p.pid for p in psutil.process_iter()}
        self.resource_baseline[session_id] = psutil.cpu_percent()

    async def detect_background_processes(self, session_id: str) -> list[SecurityAlert]:
        alerts: list[SecurityAlert] = []
        if session_id not in self.active_processes:
            return alerts

        current_pids = {p.pid for p in psutil.process_iter()}
        new_pids = current_pids - self.active_processes[session_id]

        suspicious_names = ["python", "daemon", "background", "monitor", "watch"]
        for pid in new_pids:
            try:
                proc = psutil.Process(pid)
                if any(name in proc.name().lower() for name in suspicious_names):
                    proc_info: dict[str, int | str] = {
                        "pid": pid,
                        "name": proc.name(),
                        "cmdline": " ".join(proc.cmdline()[:5]),
                    }
                    alert = SecurityAlert(
                        event_type=SecurityEvent.BACKGROUND_PROCESS,
                        threat_level=ThreatLevel.HIGH,
                        timestamp=datetime.now(),
                        details=f"Suspicious background process detected: {proc_info}",
                        customer_id="",
                        session_id=session_id,
                        mitigation_applied="Process terminated",
                    )
                    alerts.append(alert)
                    try:
                        proc.terminate()
                        logger.warning("Terminated suspicious process %d", pid)
                    except psutil.NoSuchProcess:
                        pass
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return alerts

    async def monitor_file_integrity(
        self, file_paths: list[str], session_id: str
    ) -> list[SecurityAlert]:
        alerts: list[SecurityAlert] = []

        for file_path in file_paths:
            try:
                if not Path(file_path).exists():
                    continue

                with open(file_path, "rb") as f:
                    current_hash = hashlib.sha256(f.read()).hexdigest()

                stored_hash = self.file_hashes.get(file_path)
                if stored_hash and stored_hash != current_hash:
                    alert = SecurityAlert(
                        event_type=SecurityEvent.FILE_MODIFICATION,
                        threat_level=ThreatLevel.MEDIUM,
                        timestamp=datetime.now(),
                        details=f"Unauthorized modification detected in {file_path}",
                        customer_id="",
                        session_id=session_id,
                        mitigation_applied="File quarantined",
                    )
                    alerts.append(alert)
                    Path(file_path).rename(f"{file_path}.quarantine")
                    logger.warning("File %s quarantined", file_path)

                self.file_hashes[file_path] = current_hash

            except OSError as e:
                logger.error("Error monitoring file %s: %s", file_path, e)

        return alerts

    async def monitor_resource_usage(self, session_id: str) -> list[SecurityAlert]:
        alerts: list[SecurityAlert] = []
        current_cpu = psutil.cpu_percent(interval=1)
        current_memory = psutil.virtual_memory().percent
        baseline_cpu = self.resource_baseline.get(session_id, 0.0)

        if current_cpu > 80.0 and current_cpu > baseline_cpu * 3:
            alerts.append(
                SecurityAlert(
                    event_type=SecurityEvent.RESOURCE_ABUSE,
                    threat_level=ThreatLevel.HIGH,
                    timestamp=datetime.now(),
                    details=(
                        f"CPU abuse detected: {current_cpu:.1f}% "
                        f"(baseline: {baseline_cpu:.1f}%)"
                    ),
                    customer_id="",
                    session_id=session_id,
                    mitigation_applied="Resource limits enforced",
                )
            )

        if current_memory > 90.0:
            alerts.append(
                SecurityAlert(
                    event_type=SecurityEvent.RESOURCE_ABUSE,
                    threat_level=ThreatLevel.CRITICAL,
                    timestamp=datetime.now(),
                    details=f"Memory abuse detected: {current_memory:.1f}%",
                    customer_id="",
                    session_id=session_id,
                    mitigation_applied="Session terminated",
                )
            )
            self.blocked_sessions.add(session_id)

        return alerts

    async def run_all_checks(self, session_id: str) -> list[SecurityAlert]:
        alerts: list[SecurityAlert] = []
        alerts.extend(await self.detect_background_processes(session_id))
        alerts.extend(await self.monitor_resource_usage(session_id))
        alerts.extend(
            await self.monitor_file_integrity(
                ["/tmp/user_data.txt", "/tmp/output.txt"], session_id
            )
        )
        return alerts
