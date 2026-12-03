#!/usr/bin/env bash
source "$HOME/.venvs/jetson/bin/activate"
cd "$HOME/autodrive"
python scripts/run_rl_drive.py --policy models/avoid_policy.pt --obs-dim 5 --squash tanh --action-scale 0.05 --driver l298n_hw --max-speed 0.3 --duration 15
echo; read -p "엔터로 닫기..."
