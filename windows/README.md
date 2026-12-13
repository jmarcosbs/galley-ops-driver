# Instalação no Windows

## O que o instalador faz

- Instala dois executáveis: o agente de impressão e a janela de configuração.
- Registra `GalleyOpsPrinter` como serviço automático, dependente do serviço de impressão do Windows (`Spooler`).
- Cria um atalho **Galley Ops Printer → Configurar impressoras** no menu Iniciar.
- Mantém a seleção das impressoras em `%PROGRAMDATA%\GalleyOpsPrinter\printer-config.json`. O arquivo é lido antes de cada trabalho; salvar mudanças não exige reiniciar o serviço.
- Envia a página de teste pelo próprio serviço, de modo que o teste usa a mesma conta que imprimirá os pedidos. A rota de teste só aceita conexões originadas do próprio PC.

O relatório do dashboard usa a impressora de fechamento de conta, salvo se `REPORT_PRINTER` estiver definido no ambiente do serviço. O instalador preserva a configuração ao desinstalar, para facilitar reinstalação.

## Gerar o instalador

Execute em um **Windows x64** com Python 3.12, o Python Launcher (`py`) e Inno Setup 6.3 ou mais recente instalados:

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\build.ps1
```

O script instala as dependências em `build\windows\venv`, empacota ambos os programas com PyInstaller, baixa o WinSW 2.13.0 com verificação SHA-256 e gera `build\windows\output\GalleyOpsPrinterSetup.exe`. Para uma build sem download do WinSW, passe `-WinSWBinary C:\caminho\WinSW-x64.exe_Release`. Use `-ISCCPath` se `ISCC.exe` não estiver no PATH nem no local padrão.

## Instalar e configurar

1. Instale no Windows as impressoras térmicas e os drivers fornecidos pelo fabricante. Confirme que cada uma aparece em **Impressoras e scanners** e aceita comandos ESC/POS em modo RAW.
2. Execute `GalleyOpsPrinterSetup.exe` como administrador. O instalador registra e inicia o serviço.
3. Na janela aberta ao final da instalação, escolha as filas de **Cozinha**, **Bar / copa** e **Fechamento de conta** e clique em **Salvar**.
4. Use **Testar** em cada função. O teste salva as escolhas atuais e solicita ao serviço que imprima uma página curta. Se a conta do serviço não enxergar uma fila, o teste informa a falha.
5. Confira `http://127.0.0.1:8000/health` no próprio PC e uma impressão real enviada pelo servidor pela VPN.

O serviço inicia com o Windows, inclusive antes do login. A janela só abre na primeira instalação ou pelo atalho. O serviço roda como `LocalSystem` por padrão; para impressoras de rede instaladas apenas no perfil de um usuário, instale a fila para o computador ou configure o serviço com uma conta que tenha acesso a ela. Não é preciso abrir a janela para receber trabalhos.

A API escuta em `0.0.0.0:8000` por padrão, como na instalação manual. Se a VPN ou o Firewall do Windows ainda não permitem o tráfego do servidor, autorize a porta somente para o IP do servidor na VPN. O instalador não cria uma regra ampla de firewall.

Os logs ficam na pasta `logs` dentro da instalação. Atualizações do instalador param o serviço, substituem os executáveis e iniciam o serviço novamente. A desinstalação para e remove o serviço; a seleção em `%PROGRAMDATA%` permanece.

## Diagnóstico

Em PowerShell, como administrador:

```powershell
Get-Service GalleyOpsPrinter
Get-Content 'C:\Program Files\Galley Ops Printer\logs\GalleyPrinterService.out.log' -Tail 50
```

Se **Testar** funcionar mas o servidor não alcançar a API, confira a VPN, o endereço configurado no backend e a regra de firewall. Se **Testar** falhar, confira o nome da fila, papel, spooler e acesso da conta do serviço.
