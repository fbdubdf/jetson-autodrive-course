#!/usr/bin/env bash
source "$HOME/.venvs/jetson/bin/activate"
cd "$HOME/autodrive"
python step_by_step/step4_yolo.py
echo; read -p "엔터로 닫기..."
