#!/usr/bin/env bash
source "$HOME/.venvs/jetson/bin/activate"
cd "$HOME/autodrive"
python avoid/obstacle_avoid.py --real --driver l298n_hw --max-speed 0.3 --duration 15
echo; read -p "엔터로 닫기..."
