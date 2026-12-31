# Central Dock

Uma dock modular, leve e personalizável para **Debian Linux**, construída com **Python (GTK3 + WebKit2GTK)** no backend e **HTML/CSS/JavaScript** no frontend.

Projetada inicialmente para **XFCE (X11)**, com arquitetura desacoplada pensada para suportar também **GNOME, KDE Plasma e Cinnamon** por meio de perfis JSON.

## ✨ Funcionalidades

- **Interface Web Nativa:** Efeito *glassmorphism*, bordas arredondadas e animações suaves em CSS com baixo consumo de memória RAM.
- **Redimensionamento Dinâmico:** A janela mantém apenas `72px` de altura em repouso (não bloqueia cliques nem rolagem de páginas acima da barra) e expande para `410px` somente quando um applet é aberto.
- **Ocultação Automática (Auto-Hide):** Recolhe suavemente para a borda inferior deixando uma faixa gatilho de `4px`, reaparecendo ao passar o mouse.
- **Ícones Reais do Sistema:** Resolução automática dos ícones através do `Gtk.IconTheme` (compatível com Papirus, Adwaita, Tela, etc.).
- **Applets Modulares via JSON:**
  - **Perfil Pessoal (`personal-xfce.json`):** Data/Hora, Calendário, Rede (Wi-Fi via `nmcli`), Bateria, Bluetooth (`bluetoothctl`) e Notas Rápidas (salvas em `~/.config/central-dock/notes.json`).
  - **Perfil Comunidade (`community-full.json`):** Rede, Som (`pactl` - PipeWire/PulseAudio), Bateria, Portapapeles (histórico do `Gtk.Clipboard`), Relógio/Calendário e Notificações.

## 🏗️ Arquitetura

```text
central-dock/
├── core/
│   ├── dock.py              # Gerenciamento de janela, auto-hide, ícones e ponte JS <-> Python
│   └── system_bridge.py     # Integração com D-Bus / CLI do Linux (nmcli, bluetoothctl, pactl, sysfs)
├── profiles/
│   ├── personal-xfce.json   # Configuração pessoal
│   └── community-full.json  # Configuração padrão da comunidade
├── scripts/
│   ├── setup.sh             # Instalação de dependências do Debian
│   ├── backup_rollback.sh   # Backup e restauração segura do xfce4-panel
│   └── autostart.sh         # Ativa inicialização automática na sessão
└── web/
    ├── index.html
    ├── styles/base.css
    └── js/app.js
```

### Como funciona a comunicação
1. O `dock.py` cria uma janela GTK3 transparente sem bordas (`WindowTypeHint.DOCK` no XFCE/Cinnamon) e carrega `web/index.html` via `WebKit2.WebView`.
2. O frontend envia ações em JSON via `window.webkit.messageHandlers.bridge.postMessage(...)`.
3. O `system_bridge.py` executa a consulta no sistema operacional e devolve os dados para atualizar os applets em tempo real.

## 📦 Instalação (Debian / Derivados)

1. Clone o repositório:
   ```bash
   git clone [https://github.com/SEU_USUARIO/central-dock.git](https://github.com/SEU_USUARIO/central-dock.git)
   cd central-dock
   ```

2. Faça backup do seu painel atual do XFCE (opcional, mas recomendado):
   ```bash
   chmod +x scripts/*.sh
   ./scripts/backup_rollback.sh backup
   ```

3. Instale as dependências:
   ```bash
   ./scripts/setup.sh
   ```

## 🚀 Como Usar

### Executar manualmente
```bash
# Perfil pessoal (XFCE)
python3 core/dock.py personal-xfce

# Perfil completo (Comunidade)
python3 core/dock.py community-full
```

### Iniciar automaticamente com o sistema
```bash
./scripts/autostart.sh
```

### Ocultar/desativar o painel inferior padrão do XFCE (`panel-2`)
Caso queira deixar apenas o painel superior (`panel-1`) ativo sem perder suas configurações salvas no backup:

```bash
# Opção 1: Ocultar automaticamente o panel-2
xfconf-query -c xfce4-panel -p /panels/panel-2/autohide-behavior -n -t int -s 2
xfce4-panel -r

# Opção 2: Desativar apenas o panel-2 da lista de painéis ativos
xfconf-query -c xfce4-panel -p /panels -t int -s 1 --force-array
xfce4-panel -r
```

### Reverter alterações (Rollback)
Para restaurar completamente o painel original do XFCE e remover o autostart da dock:
```bash
./scripts/backup_rollback.sh rollback
```

## 🛠️ Personalizando Apps e Ícones

Edite `profiles/personal-xfce.json` (ou crie seu próprio arquivo JSON em `profiles/`). Para descobrir o comando ou o nome do ícone de um aplicativo no Debian:
```bash
grep -E "^(Exec|Icon)=" /usr/share/applications/NOME_DO_APP.desktop
```

## 📄 Licença

MIT
