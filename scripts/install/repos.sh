# Project path under ~/dev/projects, Git URL and optional commit for fresh clones.
install_project rust/mikocal https://github.com/mikothedog/mikocal.git d64cee8f3d442d1d9ad323290666ff4e355524d1
install_project rust/mikotask https://github.com/mikothedog/mikotask.git b787d2d602a93c371c623b449eff8fffe8ae18bf
install_project rust/mikocodex https://github.com/mikothedog/mikocodex.git 0d7806ab41378881767f3cba8be68b2b64202413
install_project go/mikoai https://github.com/mikothedog/mikoai.git 83da3d1b0020747862c563a554bda2da6b711b51

# Local projects can be restored from Git once a remote is available.
install_project rust/sentinel "${SENTINEL_GIT_URL:-}"
install_project rust/mouse-battery "${MOUSE_BATTERY_GIT_URL:-}"
