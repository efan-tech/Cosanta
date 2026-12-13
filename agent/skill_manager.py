from agent.skill_loader import discover_skills


class SkillManager:

    def __init__(self):
        self.skills = {}
        self.enabled_skills = set()

        self.refresh()

    def refresh(self):
        """Discover available skills."""

        discovered = discover_skills()

        for skill in discovered:
            name = skill["name"]

            self.skills[name] = skill

        return self.list_skills()

    def list_skills(self):
        """Return all discovered skills and their status."""

        results = []

        for name, skill in sorted(self.skills.items()):

            results.append({
                "name": name,
                "description": skill["description"],
                "enabled": name in self.enabled_skills
            })

        return results

    def enable_skill(self, name):
        """Enable an installed skill."""

        if name not in self.skills:
            return False, f"Skill '{name}' was not found."

        self.enabled_skills.add(name)

        return True, f"Skill '{name}' enabled successfully."

    def disable_skill(self, name):
        """Disable an installed skill."""

        if name not in self.skills:
            return False, f"Skill '{name}' was not found."

        self.enabled_skills.discard(name)

        return True, f"Skill '{name}' disabled successfully."

    def is_enabled(self, name):
        """Check whether a skill is enabled."""

        return name in self.enabled_skills
