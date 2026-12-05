function cdd() {
	cd "$(ls -d -- */ | fzf)" || echo "Invalid directory"
}

function cwt() {
	local worktrees_dir="${WORKTREES_PATH:-$HOME/workspace/worktrees}"
	local selected
	selected=$(find "$worktrees_dir" -mindepth 2 -maxdepth 2 -type d 2>/dev/null |
		fzf --delimiter=/ --with-nth=-2.. \
			--query="$*" --prompt='Worktree > ') || return
	[[ -n "$selected" ]] && cd -- "$selected"
}

function dwt() {
	command python3 "${DOTFILES_PATH:-$HOME/.dotfiles}/scripts/git/dwt.py" "$@"
}

function j() {
	(( ${+functions[_z]} )) || source "$DOTLY_PATH/modules/z/z.sh"
	_z "$1"
}

function recent_dirs() {
	# Requires AUTO_PUSHD (enabled by zimfw/environment)
	local selected
	selected=$(dirs -p | sort -u | fzf) || return
	cd "${selected/#\~/$HOME}" || echo "Invalid directory"
}

function port() {
	local p=${1:-8080}
	local result
	result=$(lsof -i :"$p" -P -n 2>/dev/null)
	if [[ -z "$result" ]]; then
		echo "\033[0;33mNo processes on port $p\033[0m"
		return
	fi
	echo "$result" | awk '
		BEGIN { BOLD="\033[1m"; CYAN="\033[1;36m"; GREEN="\033[0;32m"; YELLOW="\033[1;33m"; RESET="\033[0m" }
		NR==1 { print BOLD CYAN $0 RESET; next }
		/LISTEN/ { print YELLOW $0 RESET; next }
		{ print GREEN $0 RESET }
	'
}
