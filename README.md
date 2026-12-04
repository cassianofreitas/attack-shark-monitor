# Attack Shark Battery Monitor

![OS](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B%20(64--bit)-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20%2B%20ctypes)-2EA043)
![Smart App Control](https://img.shields.io/badge/Smart%20App%20Control-Compatible-success)

Widget leve e nativo para a barra de tarefas do Windows que exibe, em tempo real, o nível de bateria de periféricos **Attack Shark** conectados via receptor 2.4 GHz (`VID_3151`), com visual inspirado no `claude-code-usage-monitor`.

Roda integralmente em **Python puro (`pythonw.exe`)** usando apenas a biblioteca padrão e `ctypes` sobre as DLLs nativas do Windows (`hid.dll`, `setupapi.dll`, `user32.dll`, `gdiplus.dll`, `dwmapi.dll`, `UIAutomationCore.dll`) — **sem pacotes externos (`pip`) e sem gerar `.exe` não assinado**, permanecendo totalmente compatível com o **Controle Inteligente de Aplicativos (Smart App Control)** do Windows 11.

---

## Recursos

- **Barras segmentadas de 10 blocos (10% por bloco):**
  - Sincroniza automaticamente a cor das barras (`>= 30%`) com a iluminação RGB ativa do teclado **X68 Pro HE**.
  - Muda para **amarelo** entre `20%` e `29%` e **vermelho** abaixo de `20%`.
  - Mantém a última leitura conhecida em tom discreto quando o periférico entra em modo de economia de energia (*standby*).
- **Alerta visual de bateria fraca nos LEDs do teclado (X68 Pro HE):**
  - `< 30%`: mantém o modo/animação atual do teclado na cor **amarela**.
  - `< 20%`: ativa o modo **vermelho pulsando** (*breathing*) no teclado todo.
  - Restaura automaticamente a iluminação original quando a bateria volta a `>= 32%` (com histerese para evitar oscilações) ou quando a opção é desativada.
- **Integração inteligente com a barra de tarefas:**
  - **Multi-monitor e Per-Monitor DPI v2:** arraste o widget pela barra de tarefas ou entre monitores com ajuste automático de escala.
  - **Prevenção de sobreposição via UI Automation:** detecta botão Iniciar, aplicativos abertos/fixados, bandeja, relógio e widgets de terceiros (como o `claude-code-usage-monitor`) para não ficar em cima deles.
  - **Ocultação em tela cheia:** esconde o widget automaticamente quando há jogos, vídeos ou apps em tela cheia naquele monitor e retorna ao sair.
  - **Tema claro/escuro automático:** acompanha o tema da barra de tarefas do Windows (`SystemUsesLightTheme`).
- **Ícone na bandeja e menu de contexto** com status detalhado (*Online*, *Standby* ou *Receptor desconectado*).
- **Atualizações via GitHub Releases:** verificação silenciosa em segundo plano (e manual pelo menu ou CLI) consultando `cassianofreitas/attack-shark-monitor`, com download e reinício automático em 1 clique.

---

## Dispositivos suportados

| Dispositivo | Tipo | VID | PID | Observações |
|---|---|---|---|---|
| **Attack Shark X68 Pro HE** | Teclado | `0x3151` | `0x5026` | Bateria (`0xF7`), leitura de cor RGB (`0x87`) e alerta LED (`0x07`) |
| **Attack Shark X3 Pro** | Mouse | `0x3151` | `0x503D` | Bateria (`0xF7`) via receptor 2.4 GHz |

> Outros receptores `VID_3151` que respondam ao relatório HID `0xF7` na página de uso `0xFFFF / 0x0002` (65 bytes) também contam com detecção de fallback.

---

## Requisitos

- **Windows 10 ou Windows 11 (64-bit)**
- **Python 3.10+ (64-bit)** oficial instalado (testado em Python 3.15.2)
- Nenhuma dependência externa (`pip install` não é necessário)

---

## Início rápido

Clone o repositório e execute o widget em segundo plano (sem janela de console):

```powershell
git clone https://github.com/cassianofreitas/attack-shark-monitor.git
cd attack-shark-monitor
pythonw attack_shark_monitor.pyw
```

### Comandos CLI disponíveis

| Comando | Descrição |
|---|---|
| `pythonw attack_shark_monitor.pyw` | Inicia o widget na barra de tarefas e o ícone na bandeja |
| `python attack_shark_monitor.pyw --probe` | Imprime no terminal a leitura HID ao vivo (bateria e payload hexadecimal) |
| `python attack_shark_monitor.pyw --test-led` | Executa demonstração temporária do alerta LED (amarelo → vermelho → restaura original) |
| `python attack_shark_monitor.pyw --led-yellow` | Testa o estágio amarelo no teclado salvando backup do estado original |
| `python attack_shark_monitor.pyw --led-red` | Testa o estágio vermelho pulsando no teclado |
| `python attack_shark_monitor.pyw --led-restore` | Restaura a iluminação original salva pelo teste em estágios |
| `python attack_shark_monitor.pyw --check-update` | Verifica se há nova release publicada no GitHub |
| `python attack_shark_monitor.pyw --update` | Baixa e aplica a atualização mais recente do GitHub |
| `python attack_shark_monitor.pyw --version` | Exibe a versão atual (SemVer) |

---

## Iniciar automaticamente com o Windows

Para iniciar o monitor automaticamente no logon **sem gravar no Registro** (evitando bloqueios de heurística do Smart App Control ou antivírus), crie um atalho na pasta Inicializar do usuário (`shell:startup`) apontando para o `pythonw.exe` oficial:

```powershell
$pythonw = python -c "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))"
$script  = (Resolve-Path ".\attack_shark_monitor.pyw").Path
$lnk     = Join-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup" "AttackSharkMonitor.lnk"

$wsh = New-Object -ComObject WScript.Shell
$sc  = $wsh.CreateShortcut($lnk)
$sc.TargetPath       = $pythonw
$sc.Arguments        = "`"$script`""
$sc.WorkingDirectory = Split-Path $script
$sc.Description      = "Attack Shark Battery Monitor"
$sc.Save()
```

> **Dica:** se a pasta do projeto estiver dentro do **OneDrive**, marque o diretório como **"Sempre manter neste dispositivo"** para garantir que os arquivos estejam disponíveis localmente durante o boot.

---

## Controles e menu de contexto

- **Arrastar com o botão esquerdo:** move o widget pela barra de tarefas ou entre monitores (segure `Shift` + arraste se a posição estiver travada).
- **Clique esquerdo no ícone da bandeja:** força uma nova leitura HID/RGB e exibe o widget.
- **Clique direito (no widget ou no ícone da bandeja):**
  - Status atual de **X68 Pro HE** e **X3 Pro**
  - **Atualizar agora**
  - **Travar posição**
  - **Evitar sobreposição**
  - **Alerta LED de bateria**
  - **Verificar atualizações...** / **Atualizar para vX.Y.Z...**
  - **Sair**

---

## Configuração

As preferências são salvas automaticamente de forma atômica em `%APPDATA%\AttackSharkMonitor\config.ini`:

| Chave | Padrão | Descrição |
|---|---|---|
| `OffsetFromRight` | `320` | Distância em pixels a partir da área de notificação |
| `Locked` | `False` | Trava o arraste sem `Shift` |
| `PollSeconds` | `15` | Intervalo de leitura HID em segundos (`3` a `300`) |
| `MonitorDeviceName` | *(vazio)* | Monitor selecionado (ex.: `\\.\DISPLAY1`); vazio usa o principal |
| `AvoidOverlap` | `True` | Desvia de ícones, bandeja e widgets de terceiros |
| `BatteryLedAlert` | `True` | Ativa alertas automáticos de bateria nos LEDs do teclado |
| `SavedLedParam` | *(vazio)* | Hex (`LEDPARAM` de 7 bytes) salvo antes de um alerta ativo para restauração |

Logs de exceções não tratadas (se ocorrerem) são gravados em `%APPDATA%\AttackSharkMonitor\error.log`.

---

## Testes

Execute a suíte unitária completa (parser HID `0xF7`, algoritmo de layout e intervalos, máquina de estados/histerese dos LEDs, persistência atômica do `config.ini` e renderização GDI+):

```powershell
# Apenas testes unitários
python py\tests.py

# Testes unitários + validação ao vivo de HID e UI Automation
python py\tests.py --live
```

---

## Estrutura do projeto

```text
Attack Shark/
├── attack_shark_monitor.pyw   # Ponto de entrada (DPI awareness, CLI, single-instance mutex)
├── py/
│   ├── __init__.py
│   ├── config_store.py        # Persistência atômica de config.ini, tema do sistema e error.log
│   ├── hid_battery_reader.py  # Enumeração SetupAPI e consultas HID 0xF7 via hid.dll
│   ├── led_alert_controller.py# Controle de LEDs e leitura RGB via relay 2.4 GHz (0x87 / 0x07)
│   ├── taskbar_layout.py      # Multi-monitor, DPI, detecção de tela cheia e obstáculos UIA
│   ├── gdiplus_renderer.py    # Renderização 32bpp PARGB (widget + ícone da bandeja) via gdiplus.dll
│   ├── taskbar_widget.py      # Janela Win32 layered, bandeja, menu, arraste e timers
│   ├── updater.py             # Verificação e auto-atualização via GitHub Releases
│   └── tests.py               # Suíte de testes unitários e validação ao vivo
├── CHANGELOG.md               # Histórico de versões (Keep a Changelog 1.0.0)
├── LICENSE                    # Licença MIT
└── README.md
```

---

## Notas técnicas

- **Protocolo HID (`VID_3151`):** o status da bateria é consultado via *Feature Report* de 65 bytes (`0x00, 0xF7`) na interface vendor `UsagePage=0xFFFF, Usage=0x0002`. O controle de iluminação do X68 Pro HE utiliza o *relay* do receptor (`0xF6 0x0A`, `0xFC`, `0x8F` para validar o Device ID `2901`, `0x87` para leitura e `0x07` para escrita de `LEDPARAM`).
- **Instância única:** controlada pelo mutex nomeado `Local\AttackSharkMonitor_SingleInstance`.
- **Desempenho:** o loop de manutenção (`250 ms`) usa pré-filtragem por `GetWindowRect` antes de consultar atributos do DWM (`DwmGetWindowAttribute`), e a varredura periódica de obstáculos UIA ocorre em thread separada a cada `15 s`.

---

## Versionamento

Este projeto adota o **[Versionamento Semântico (SemVer)](https://semver.org/lang/pt-BR/)** (`MAJOR.MINOR.PATCH` e tags `vX.Y.Z`) em conjunto com o **[CHANGELOG.md](CHANGELOG.md)** no formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).
