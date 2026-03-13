import os
import re
import shlex
import shutil
import subprocess
import time

import requests


CHAPTER_PATTERN = re.compile(r"(c(\d+)|ch\.\s*(\d+[a-zA-Z]*))", re.IGNORECASE)


class MangaDownloader:
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger

    def send_discord_message(self, content):
        if not self.config.discord_webhook_url:
            self.logger.warning("Discord webhook URL not configured, skipping notification")
            return

        try:
            response = requests.post(self.config.discord_webhook_url, json={"content": content}, timeout=10)
            if response.status_code != 204:
                self.logger.error(
                    "Failed to send message to Discord: %s, %s",
                    response.status_code,
                    response.text,
                )
        except requests.RequestException as exc:
            self.logger.error("Failed to send message to Discord: %s", exc)

    def run_command(self, command, check=True):
        self.logger.info("Running command: %s", " ".join(shlex.quote(part) for part in command))
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        output_lines = []

        assert process.stdout is not None
        for raw_line in process.stdout:
            line = raw_line.rstrip()
            output_lines.append(line)
            if line:
                self.logger.info("%s", line)

        return_code = process.wait()
        stdout = "\n".join(output_lines)
        if check and return_code != 0:
            raise subprocess.CalledProcessError(return_code, command, output=stdout)

        return subprocess.CompletedProcess(command, return_code, stdout=stdout, stderr=None)

    def find_download_dir(self, manga_name):
        manga_download_dir = os.path.join(self.config.download_dir, manga_name)
        if os.path.exists(manga_download_dir):
            return manga_download_dir

        self.logger.warning("Expected directory not found: %s", manga_download_dir)
        downloaded_dirs = [
            directory
            for directory in os.listdir(self.config.download_dir)
            if os.path.isdir(os.path.join(self.config.download_dir, directory))
        ]
        self.logger.info("Available directories in %s: %s", self.config.download_dir, downloaded_dirs)

        current_time = time.time()
        recent_dirs = []
        for directory in downloaded_dirs:
            dir_path = os.path.join(self.config.download_dir, directory)
            dir_mtime = os.path.getmtime(dir_path)
            if current_time - dir_mtime < 60:
                recent_dirs.append(directory)

        if len(recent_dirs) == 1:
            actual_name = recent_dirs[0]
            resolved_dir = os.path.join(self.config.download_dir, actual_name)
            self.logger.info("Found recently created directory: %s", resolved_dir)
            self.logger.info(
                "NOTE: mloader uses '%s' but your manga_list.json has '%s'",
                actual_name,
                manga_name,
            )
            return resolved_dir

        self.logger.error("Could not determine which directory mloader created. Recent directories: %s", recent_dirs)
        self.send_discord_message(f"Error: Could not find download directory for {manga_name}")
        return None

    def extract_chapter_number(self, filename):
        match = CHAPTER_PATTERN.search(filename)
        if not match:
            self.logger.error("Failed to extract chapter number from %s, using 'Unknown'", filename)
            self.send_discord_message(f"Failed to extract chapter number from {filename}, using 'Unknown'")
            return "Unknown"

        return match.group(2) or match.group(3)

    def ensure_remote_config(self):
        missing = []
        if not self.config.remote_host:
            missing.append("REMOTE_HOST")
        if not self.config.remote_user:
            missing.append("REMOTE_USER")
        if not self.config.base_remote_dir:
            missing.append("BASE_REMOTE_DIR")
        if missing:
            raise RuntimeError(f"Missing required remote configuration: {', '.join(missing)}")

    def download_manga(self, manga_name, manga_id):
        try:
            self.ensure_remote_config()
            os.makedirs(self.config.download_dir, exist_ok=True)

            mloader_path = (
                shutil.which(self.config.mloader_bin)
                if os.path.sep not in self.config.mloader_bin
                else self.config.mloader_bin
            )
            if not mloader_path or not os.path.exists(mloader_path):
                raise RuntimeError(f"mloader not found: {self.config.mloader_bin}")

            self.logger.info("Downloading the latest chapter for %s (Title ID: %s)", manga_name, manga_id)
            self.run_command([mloader_path, "-t", str(manga_id), "-l", "-o", self.config.download_dir])
            self.logger.info("Successfully downloaded the latest chapter of %s", manga_name)

            manga_download_dir = self.find_download_dir(manga_name)
            if not manga_download_dir:
                return False

            cbz_files = [filename for filename in os.listdir(manga_download_dir) if filename.endswith(".cbz")]
            if not cbz_files:
                self.logger.warning("No CBZ file found for %s (Title ID: %s)", manga_name, manga_id)
                self.send_discord_message(f"No CBZ file found for {manga_name} (Title ID: {manga_id})")
                return False

            latest_cbz = max(cbz_files)
            chapter_number = self.extract_chapter_number(latest_cbz)

            old_file_path = os.path.join(manga_download_dir, latest_cbz)
            new_file_name = f"{manga_name} ch. {chapter_number}.cbz"
            new_file_path = os.path.join(manga_download_dir, new_file_name)
            if old_file_path != new_file_path:
                os.rename(old_file_path, new_file_path)
                self.logger.info("Renamed file to %s", new_file_name)
            else:
                self.logger.info("File already matches target name: %s", new_file_name)

            remote_dir = os.path.join(self.config.base_remote_dir, manga_name)
            remote_file_path = f"{remote_dir}/{new_file_name}"
            remote_target = f"{self.config.remote_user}@{self.config.remote_host}"

            self.logger.info("Checking if file exists on server: %s:%s", remote_target, remote_file_path)
            check_result = self.run_command(
                [
                    "ssh",
                    remote_target,
                    f"test -f {shlex.quote(remote_file_path)} && echo exists || echo not_exists",
                ],
                check=False,
            )
            check_lines = [line.strip() for line in check_result.stdout.splitlines() if line.strip()]
            check_status = check_lines[-1] if check_lines else ""
            self.logger.info("Remote file check output: %s", check_status or "<empty>")

            if check_result.returncode != 0 and check_status not in {"exists", "not_exists"}:
                raise subprocess.CalledProcessError(
                    check_result.returncode,
                    check_result.args,
                    output=check_result.stdout,
                )

            if check_status == "exists":
                self.logger.info("File already exists on server, skipping transfer: %s", new_file_name)
                self.send_discord_message(f"Skipped: {new_file_name} already exists on server")
                os.remove(new_file_path)
                self.logger.info("Local CBZ file deleted: %s", new_file_path)
                return "skipped"

            self.logger.info("File does not exist on server, creating remote directory: %s:%s", remote_target, remote_dir)
            self.run_command(["ssh", remote_target, f"mkdir -p {shlex.quote(remote_dir)}"])
            self.run_command(["rsync", "-avz", "--progress", new_file_path, f"{remote_target}:{remote_dir}"])

            self.logger.info("File transfer complete: %s:%s", remote_target, remote_dir)
            self.send_discord_message(f"File transfer complete: {new_file_name} transferred to server")

            os.remove(new_file_path)
            self.logger.info("CBZ file deleted from host: %s", new_file_path)
            return True

        except (RuntimeError, subprocess.CalledProcessError, OSError) as exc:
            self.logger.error("Error processing %s: %s", manga_name, exc)
            self.send_discord_message(f"Error processing {manga_name}: {exc}")
            return False
