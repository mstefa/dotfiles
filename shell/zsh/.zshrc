#!/usr/bin/env zsh
# Uncomment for debug with `zprof`
# zmodload zsh/zprof

# Guard against double compinit on re-source
if (( ${+_comps} )); then
	unset _comps
	unfunction compinit 2>/dev/null
	autoload -Uz compinit
fi

# ZSH Ops
setopt HIST_IGNORE_ALL_DUPS
setopt HIST_FCNTL_LOCK
setopt +o nomatch
# setopt autopushd

# Plugin options (must be set before loading plugins)
ZSH_HIGHLIGHT_HIGHLIGHTERS=(main brackets)
ZSH_AUTOSUGGEST_USE_ASYNC=true
ZSH_HIGHLIGHT_MAXLENGTH=300

# Custom completions and themes (must be set before compinit via Zim)
fpath=("$DOTFILES_PATH/shell/zsh/themes" "$DOTFILES_PATH/shell/zsh/completions" "$DOTLY_PATH/shell/zsh/themes" "$DOTLY_PATH/shell/zsh/completions" $fpath)

# Start Zim (runs compinit internally)
source "$ZIM_HOME/init.zsh"

# Allow cmux to create per-terminal history files while preserving NO_CLOBBER.
setopt APPEND_CREATE

source "$DOTFILES_PATH/shell/init.sh"

autoload -Uz promptinit && promptinit
prompt ${DOTLY_THEME:-codely}

source "$DOTLY_PATH/shell/zsh/bindings/dot.zsh"
source "$DOTLY_PATH/shell/zsh/bindings/reverse_search.zsh"
source "$DOTFILES_PATH/shell/zsh/key-bindings.zsh"

# ------------------------------------------------------------------------------
# Lazy-loaded CLI Tools & Version Managers
# ------------------------------------------------------------------------------

# Lazy load goenv
function go gofmt goenv {
	unset -f go gofmt goenv
	eval "$(goenv init -)"
	"$0" "$@"
}

# Lazy load NVM
function nvm node npm npx yarn pnpm {
	unset -f nvm node npm npx yarn pnpm
	[ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
	[ -s "$NVM_DIR/bash_completion" ] && \. "$NVM_DIR/bash_completion"
	"$0" "$@"
}

# Google Cloud SDK
if [ -f "$HOME/google-cloud-sdk/path.zsh.inc" ]; then
	source "$HOME/google-cloud-sdk/path.zsh.inc"
fi

function gcloud {
	unset -f gcloud
	if [ -f "$HOME/google-cloud-sdk/completion.zsh.inc" ]; then
		source "$HOME/google-cloud-sdk/completion.zsh.inc"
	fi
	gcloud "$@"
}

# iTerm2 shell integration
test -e "${HOME}/.iterm2_shell_integration.zsh" && source "${HOME}/.iterm2_shell_integration.zsh"

# Ensure cmux can save per-terminal history before its prompt hook runs.
_cmux_ensure_history_directory() {
	[[ -n "${CMUX_HISTORY_FILE:-}" ]] || return 0
	if [[ ! -d "${CMUX_HISTORY_FILE:h}" ]]; then
		command mkdir -p -- "${CMUX_HISTORY_FILE:h}" || return 1
	fi
	return 0
}
precmd_functions=(_cmux_ensure_history_directory ${precmd_functions:#_cmux_ensure_history_directory})
