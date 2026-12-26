export EDITOR=nvim
export VISUAL=nvim
export STARSHIP_CONFIG="${XDG_STATE_HOME:-$HOME/.local/state}/theme/current/starship/starship.toml"
if [[ ! -s $STARSHIP_CONFIG || ! -r $STARSHIP_CONFIG ]]; then
    export STARSHIP_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/starship/starship.toml"
fi
export PATH="$HOME/.local/bin:$PATH"
export GOPATH=$HOME/go
export PATH=$PATH:$GOPATH/bin

export ANDROID_HOME="/opt/android-sdk"
export ANDROID_SDK_ROOT="/opt/android-sdk"
export PATH="$PATH:$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools"

