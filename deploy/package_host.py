"""Create a credentials-free Linux host kit from explicitly selected inputs."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "": ".dockerignore .env.example compose.yaml",
    "docs": "CLOUD_HOSTING.md",
    "deploy": "Dockerfile check_worker.py modal_stt.py modal-requirements.txt",
    "backend": "requirements.lock actor.py cloud.py directory.py game.py habits.py korean.py ledger.py liar_words.py live.py membership.py oauth.py party.py pipeline.py playtest.py poll_bank.py prompts.py pronunciation.py reading_cards.py recovery.py topics.py",
    "poc": "commands.cjs directory.cjs frames.cjs guild_commands.cjs moderation.cjs room_voice.cjs sounds.cjs sound.py voice_receiver.py package.json package-lock.json",
    "frontend": "center.css center.tsx index.html login.html package.json package-lock.json public/assets/secret.svg rules.json src.tsx style.css tsconfig.json",
}


def main():
    kit = ROOT / ".runtime/zasmine-cloud.zip"
    kit.parent.mkdir(exist_ok=True)
    with ZipFile(kit, "w", ZIP_DEFLATED) as archive:
        for folder, files in FILES.items():
            for filename in files.split():
                path = ROOT / folder / filename
                if path.resolve() != path or not path.is_file():
                    raise ValueError(filename)
                archive.write(path, path.relative_to(ROOT))
    with ZipFile(kit) as archive:
        assert archive.testzip() is None
        print(kit.name, len(archive.namelist()), "files")


if __name__ == "__main__":
    main()
