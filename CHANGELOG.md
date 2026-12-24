# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

## [1.1.0] - 2026-12-24

### Alterado
- Alerta vermelho (barras do widget/bandeja e modo vermelho pulsando nos LEDs do teclado **X68 Pro HE**) movido para `< 30%`, mantendo a restauração automática do LED original em `>= 32%` com histerese.
- Demonstração `--test-led` atualizada para ir direto ao modo vermelho pulsando e restaurar a iluminação original.

### Removido
- Estágio de aviso amarelo (`20%`–`29%`) nas barras do widget, no ícone da bandeja e nos alertas LED do teclado.
- Comando CLI `--led-yellow`.

## [1.0.0] - 2026-12-03

### Adicionado
- Implementação completa em Python puro (`attack_shark_monitor.pyw` + pacote `py/`) utilizando apenas biblioteca padrão e `ctypes` sobre DLLs nativas do Windows, compatível com o Controle Inteligente de Aplicativos (Smart App Control) e sem necessidade de `.exe` compilado.
- Leitura HID `0xF7` via `hid.dll` e `setupapi.dll` para os receptores 2.4 GHz (`VID_3151`) do teclado **Attack Shark X68 Pro HE** (`PID_5026`) e mouse **Attack Shark X3 Pro** (`PID_503D`), mantendo o último nível conhecido em modo *standby*.
- Widget transparente para a barra de tarefas (`UpdateLayeredWindow` + GDI+) com 10 blocos de 10%, tema claro/escuro automático, *tooltip* detalhado e ícone dinâmico na bandeja.
- Sincronização da cor das barras (`>= 30%`) com a cor RGB ativa do X68 Pro HE e alertas automáticos nos LEDs do teclado (`< 30%` amarelo preservando modo/animação; `< 20%` vermelho pulsando; restauração automática em `>= 32%`).
- Suporte multi-monitor com arraste livre (ou `Shift` + arraste quando travado), escala Per-Monitor DPI v2, prevenção de sobreposição via UI Automation (`UIAutomationCore.dll`) e ocultação automática em tela cheia com pré-filtragem otimizada por `GetWindowRect`.
- Persistência atômica de preferências em `%APPDATA%\AttackSharkMonitor\config.ini`, registro de erros em `error.log` e trava de instância única (`Local\AttackSharkMonitor_SingleInstance`).
- Comandos CLI (`--probe`, `--test-led`, `--led-yellow`, `--led-red`, `--led-restore`, `--check-update`, `--update`, `--version`) e suíte de testes unitários e ao vivo em `py/tests.py`.
- Verificação automática e sob demanda de atualizações via GitHub Releases (`cassianofreitas/attack-shark-monitor`) pelo menu de contexto e CLI, com validação de sintaxe e reinício automático.
- Documentação em `README.md`, licença MIT (`LICENSE`) e `.gitignore`.

[Não lançado]: https://github.com/cassianofreitas/attack-shark-monitor/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/cassianofreitas/attack-shark-monitor/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/cassianofreitas/attack-shark-monitor/releases/tag/v1.0.0
