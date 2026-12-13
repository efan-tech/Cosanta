from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
SKILLS_DIR = BASE_DIR / "skills"


def discover_skills():
    """
    Discover available skills by scanning the skills directory.
    """

    discovered = []

    if not SKILLS_DIR.exists():
        return discovered

    for skill_folder in sorted(SKILLS_DIR.iterdir()):

        if not skill_folder.is_dir():
            continue

        skill_file = skill_folder / "SKILL.md"

        if not skill_file.exists():
            continue

        try:
            content = skill_file.read_text(encoding="utf-8")

            discovered.append({
                "name": skill_folder.name,
                "path": str(skill_folder),
                "file": str(skill_file),
                "description": extract_description(content),
                "instructions": content
            })

        except OSError as error:
            print(
                f"Could not load skill {skill_folder.name}: {error}"
            )

    return discovered


def extract_description(content):
    """
    Extract the description field from SKILL.md.
    """

    for line in content.splitlines():

        if line.lower().startswith("description:"):
            return line.split(":", 1)[1].strip()

    return "No description provided."


def get_skill(name):
    """
    Retrieve a skill by name.
    """

    for skill in discover_skills():

        if skill["name"].lower() == name.lower():
            return skill

    return None
