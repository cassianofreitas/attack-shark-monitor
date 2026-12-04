from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from typing import Dict, Optional, Tuple

from . import GITHUB_REPO, __version__

_TRUSTED_GITHUB_HOSTS = {
    "api.github.com",
    "github.com",
    "codeload.github.com",
    "objects.githubusercontent.com",
}

_ALLOWED_ROOT_FILES = {
    "attack_shark_monitor.pyw",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    ".gitignore",
}

_MAX_ZIP_BYTES = 15 * 1024 * 1024  # 15 MB safety cap
_SEMVER_RE = re.compile(r"^[vV]?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


class ReleaseInfo:
    def __init__(
        self,
        version: str,
        tag_name: str,
        html_url: str,
        zipball_url: str,
        notes: str = "",
    ) -> None:
        self.version = version
        self.tag_name = tag_name
        self.html_url = html_url
        self.zipball_url = zipball_url
        self.notes = notes


def parse_semver(version_str: Optional[str]) -> Optional[Tuple[int, int, int]]:
    if not version_str:
        return None
    m = _SEMVER_RE.match(version_str.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def is_newer_version(latest: Optional[str], current: Optional[str]) -> bool:
    latest_core = parse_semver(latest)
    current_core = parse_semver(current)
    if latest_core is None or current_core is None:
        return False
    if latest_core != current_core:
        return latest_core > current_core

    latest_m = _SEMVER_RE.match((latest or "").strip())
    current_m = _SEMVER_RE.match((current or "").strip())
    latest_pre = bool(latest_m and latest_m.group(4))
    current_pre = bool(current_m and current_m.group(4))
    return current_pre and not latest_pre


def is_trusted_github_url(url: Optional[str]) -> bool:
    if not url:
        return False
    try:
        parsed = urllib.parse.urlparse(url.strip())
    except Exception:
        return False
    if parsed.scheme.lower() != "https":
        return False
    host = (parsed.hostname or "").lower()
    return host in _TRUSTED_GITHUB_HOSTS


def _is_allowed_update_path(rel_path: str) -> bool:
    if not rel_path:
        return False
    norm = rel_path.replace("\\", "/").lstrip("/")
    if not norm or norm.endswith("/"):
        return False
    if ":" in norm:
        return False
    parts = norm.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    if len(parts) == 1:
        return parts[0] in _ALLOWED_ROOT_FILES
    if len(parts) == 2 and parts[0] == "py":
        return parts[1].endswith(".py")
    return False


def check_latest_release(
    repo: str = GITHUB_REPO,
    current_version: str = __version__,
    timeout: float = 10.0,
) -> Tuple[Optional[ReleaseInfo], Optional[str]]:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"AttackSharkMonitor/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(1024 * 1024)
        data = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None, "Nenhuma release publicada ainda no GitHub."
        return None, f"Erro ao consultar o GitHub (HTTP {exc.code})."
    except urllib.error.URLError as exc:
        return None, f"Sem conexão com o GitHub: {exc.reason}"
    except Exception as exc:
        return None, f"Falha ao verificar atualizações: {exc}"

    tag_name = str(data.get("tag_name") or "").strip()
    parsed = parse_semver(tag_name)
    if parsed is None:
        return None, "Tag de release inválida no GitHub."

    clean_version = f"{parsed[0]}.{parsed[1]}.{parsed[2]}"
    html_url = str(data.get("html_url") or f"https://github.com/{repo}/releases/latest").strip()
    zipball_url = str(data.get("zipball_url") or "").strip()
    if not zipball_url:
        zipball_url = f"https://github.com/{repo}/archive/refs/tags/{tag_name}.zip"
    if not is_trusted_github_url(zipball_url):
        return None, "URL de download fora dos domínios confiáveis do GitHub."

    notes = str(data.get("body") or "").strip()
    info = ReleaseInfo(
        version=clean_version,
        tag_name=tag_name,
        html_url=html_url,
        zipball_url=zipball_url,
        notes=notes,
    )

    if is_newer_version(tag_name, current_version):
        return info, None
    return None, None


def apply_update_from_zip_bytes(zip_bytes: bytes, target_dir: str) -> Tuple[bool, str]:
    if not zip_bytes:
        return False, "Pacote de atualização vazio."
    if not target_dir or not os.path.isdir(target_dir):
        return False, "Diretório de destino inválido."

    staged: Dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
            members = [m for m in zf.infolist() if not m.is_dir()]
            if not members:
                return False, "Arquivo ZIP sem arquivos."

            # GitHub release archives wrap contents in a single top-level directory (<owner>-<repo>-<ref>/)
            first_segments = {m.filename.replace("\\", "/").split("/", 1)[0] for m in members if "/" in m.filename.replace("\\", "/")}
            strip_prefix = (next(iter(first_segments)) + "/") if len(first_segments) == 1 else ""

            for info in members:
                raw_name = info.filename.replace("\\", "/")
                rel_path = raw_name[len(strip_prefix) :] if strip_prefix and raw_name.startswith(strip_prefix) else raw_name
                if not _is_allowed_update_path(rel_path):
                    continue
                if info.file_size > 2 * 1024 * 1024:
                    return False, f"Arquivo inesperado muito grande: {rel_path}"
                staged[rel_path] = zf.read(info.filename)
    except zipfile.BadZipFile:
        return False, "Arquivo ZIP de atualização inválido ou corrompido."
    except Exception as exc:
        return False, f"Falha ao extrair atualização: {exc}"

    if "attack_shark_monitor.pyw" not in staged or "py/__init__.py" not in staged:
        return False, "Pacote de atualização incompleto (arquivos principais ausentes)."

    # Validate Python syntax for every script before modifying any file on disk
    for rel_path, content in staged.items():
        if rel_path.endswith(".py") or rel_path.endswith(".pyw"):
            try:
                compile(content, rel_path, "exec")
            except SyntaxError as exc:
                return False, f"Erro de sintaxe em {rel_path} (linha {exc.lineno}): {exc.msg}"

    try:
        for rel_path, content in staged.items():
            dest_path = os.path.abspath(os.path.join(target_dir, rel_path.replace("/", os.sep)))
            base_abs = os.path.abspath(target_dir)
            if not dest_path.startswith(base_abs + os.sep):
                return False, f"Caminho bloqueado fora da pasta do projeto: {rel_path}"

            dest_parent = os.path.dirname(dest_path)
            if dest_parent and not os.path.isdir(dest_parent):
                os.makedirs(dest_parent, exist_ok=True)

            tmp_path = dest_path + ".update.tmp"
            with open(tmp_path, "wb") as f:
                f.write(content)
            os.replace(tmp_path, dest_path)
    except Exception as exc:
        return False, f"Falha ao gravar arquivos atualizados: {exc}"

    return True, "Atualização aplicada com sucesso."


def download_and_apply_update(
    release: ReleaseInfo, target_dir: str, timeout: float = 30.0
) -> Tuple[bool, str]:
    if release is None or not is_trusted_github_url(release.zipball_url):
        return False, "URL de download inválida ou não confiável."

    req = urllib.request.Request(
        release.zipball_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"AttackSharkMonitor/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            if not is_trusted_github_url(final_url):
                return False, "Redirecionamento fora dos domínios confiáveis do GitHub."
            zip_bytes = resp.read(_MAX_ZIP_BYTES + 1)
            if len(zip_bytes) > _MAX_ZIP_BYTES:
                return False, "Pacote de atualização excedeu o limite de tamanho."
    except urllib.error.HTTPError as exc:
        return False, f"Erro ao baixar atualização (HTTP {exc.code})."
    except urllib.error.URLError as exc:
        return False, f"Falha de rede ao baixar atualização: {exc.reason}"
    except Exception as exc:
        return False, f"Erro ao baixar atualização: {exc}"

    return apply_update_from_zip_bytes(zip_bytes, target_dir)


def spawn_restarted_instance(script_path: str) -> None:
    creation_flags = 0
    if hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
        creation_flags |= subprocess.CREATE_NEW_PROCESS_GROUP
    if hasattr(subprocess, "DETACHED_PROCESS"):
        creation_flags |= subprocess.DETACHED_PROCESS

    work_dir = os.path.dirname(os.path.abspath(script_path))
    subprocess.Popen(
        [sys.executable, os.path.abspath(script_path), "--wait-restart"],
        cwd=work_dir,
        close_fds=True,
        creationflags=creation_flags,
    )
