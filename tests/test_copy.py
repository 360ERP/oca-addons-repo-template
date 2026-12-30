from pathlib import Path

import packaging.version
import yaml
from copier import run_copy

# Change this one in case it becomes a mandatory check
SOME_PYLINT_OPTIONAL_CHECK = "redefined-builtin"

# These are arbitrarily picked, but in case anything changes (very unlikely),
# modify these variables to avoid failing tests
REPO_SLUG = "server-tools"
REPO_ID = 149


def read_and_parse_precommit_rev(tmp_path: Path, repo: str):
    # Attempt to find the rev of a pre-commit repo.
    # If it found, return the actual version, if it's not return 0.0.0.
    config = yaml.safe_load((tmp_path / ".pre-commit-config.yaml").read_text())
    entry = next(
        filter(lambda r: r.get("repo", "") == repo, config.get("repos", [])), {}
    )
    return packaging.version.parse(entry.get("rev", "0.0.0"))


def test_bootstrap(tmp_path: Path, odoo_version: float, cloned_template: Path):
    """Test that a project is properly bootstrapped."""
    data = {
        "odoo_version": odoo_version,
        "repo_slug": REPO_SLUG,
    }
    run_copy(str(cloned_template), tmp_path, data=data, defaults=True)
    # When loading YAML files, we are also testing their syntax is correct, which
    # can be a little bit tricky due to the way both Jinja and YAML handle whitespace
    answers = yaml.safe_load((tmp_path / ".copier-answers.yml").read_text())
    for key, value in data.items():
        assert answers[key] == value
    # 360ERP: all other questions are hidden, so their answers are not recorded
    assert {key for key in answers if not key.startswith("_")} == set(data)
    # Assert linter config files look like they were looking before
    pylintrc_mandatory = (tmp_path / ".pylintrc-mandatory").read_text()
    assert "disable=all\n" in pylintrc_mandatory
    assert "enable=" in pylintrc_mandatory
    pylint_odoo_version = read_and_parse_precommit_rev(
        tmp_path, "https://github.com/OCA/pylint-odoo"
    )
    valid_odoo_versions = "valid_odoo_versions"
    if pylint_odoo_version >= packaging.version.parse("v8.0.5"):
        # versions of pylint-odoo >= 8.0.5 use dashes for keys, rather than
        # underscores
        valid_odoo_versions = "valid-odoo-versions"
    assert f"{valid_odoo_versions}={odoo_version}" in pylintrc_mandatory
    if odoo_version >= 13:
        expected_deprecated_modules = "pdb,pudb,ipdb,bs4"
        if odoo_version >= 20:
            expected_deprecated_modules += ",pytz"
        assert "[IMPORTS]" in pylintrc_mandatory
        assert f"deprecated-modules={expected_deprecated_modules}" in pylintrc_mandatory
        assert "deprecated-module," in pylintrc_mandatory
    assert SOME_PYLINT_OPTIONAL_CHECK not in pylintrc_mandatory
    if odoo_version >= 13:
        # 360ERP: our own author, and proprietary licenses are allowed
        assert "required-authors=360 ERP\n" in pylintrc_mandatory.replace("_", "-")
        assert ",OPL-1,Other proprietary\n" in pylintrc_mandatory
    pylintrc_optional = (tmp_path / ".pylintrc").read_text()
    assert "disable=all\n" in pylintrc_optional
    assert "# This .pylintrc contains" in pylintrc_optional
    assert f"{valid_odoo_versions}={odoo_version}" in pylintrc_optional
    if odoo_version >= 13:
        assert f"deprecated-modules={expected_deprecated_modules}" in pylintrc_optional
        assert "deprecated-module," in pylintrc_optional
    assert SOME_PYLINT_OPTIONAL_CHECK in pylintrc_optional
    # 360ERP: ruff is used for all versions
    ruff = (tmp_path / ".ruff.toml").read_text()
    assert "[lint]" in ruff
    assert 'author = "360ERP"' in ruff
    assert not (tmp_path / ".isort.cfg").exists()
    # 360ERP: copyright headers are inserted automatically
    assert "360ERP" in (tmp_path / ".copyright_template").read_text()
    pre_commit_config = yaml.safe_load(
        (tmp_path / ".pre-commit-config.yaml").read_text()
    )
    hooks = [
        hook["id"] for repo in pre_commit_config["repos"] for hook in repo["hooks"]
    ]
    assert "autocopyright" in hooks
    assert not (tmp_path / ".gitmodules").is_file()
    # Workflows for the subprojects are copied
    assert (tmp_path / ".github" / "workflows" / "pre-commit.yml").is_file()
    # 360ERP: these workflows are disabled
    assert not (tmp_path / ".github" / "workflows" / "test.yml").exists()
    assert not (tmp_path / ".github" / "workflows" / "stale.yml").exists()
    # Workflows for the template itself are not copied
    assert not (tmp_path / ".github" / "workflows" / "lint.yml").is_file()
    # 360ERP: these files are not provided by the template
    for file_ in ("LICENSE", "README.md", "renovate.json"):
        assert not (tmp_path / file_).exists()
    # Assert no stuff specific for this repo is found
    garbage = (
        "setup.cfg",
        "tests",
        "vendor",
        "version-specific",
        "copier.yml",
        ".gitmodules",
        "poetry.lock",
        "pyproject.toml",
    )
    for file_ in garbage:
        assert not (tmp_path / file_).exists()
