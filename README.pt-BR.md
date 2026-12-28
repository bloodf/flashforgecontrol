# Flashforge Control

[English](README.md) · Português brasileiro

Acompanhe sua Flashforge pela rede local em uma aba do OrcaSlicer. Confira camada, tempo restante, temperaturas e filamentos sem sair do fatiador.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/flashforgecontrol-hero-dark-pt-BR.png">
  <img src="assets/readme/flashforgecontrol-hero-light-pt-BR.png" alt="Flashforge AD5X e painel do Flashforge Control com dados simulados" width="100%">
</picture>

[Galeria](assets/orca-cloud) · [Cena editável do Blender](assets/source/ad5x.blend)

O projeto está disponível como código-fonte. A imagem é uma ilustração e o painel usa dados simulados. A instalação no OrcaSlicer e o funcionamento em impressora física ainda precisam de validação.

## Como gerar e testar o plugin

Use Python 3.12, Node.js 24, npm e Google Chrome. No diretório do repositório, execute os comandos abaixo. Defina `CHROME_PATH` se o Chrome estiver em outro local.

```sh
cd ui
npm ci --ignore-scripts
npm run build
cd ..
python3 scripts/build.py
python3 -m unittest discover -s tests -v
```

No gerenciador de plugins do OrcaSlicer, escolha **Instalar plugin local** e selecione `dist/flashforgecontrol_any.whl`. Ative o plugin e abra **Flashforge Control**. A soma de verificação fica em `dist/SHA256SUMS`. O pacote inclui a interface Vue e as licenças de terceiros. A execução usa a biblioteca padrão do Python e a API do OrcaSlicer.

Os testes usam impressoras simuladas e um substituto local da interface do OrcaSlicer. Consulte o [roteiro de validação](docs/release.md).

## Conexão

O painel usa a API HTTP local na porta 8898 das famílias Adventurer 5M e 5M Pro, AD5X, Creator 5 e Creator 5 Pro. O firmware determina quais informações e comandos estão disponíveis.

1. Ative o modo de rede local na impressora. Anote o endereço IPv4 privado, o número de série e o código de verificação.
2. Selecione **Adicionar impressora**, preencha os dados e escolha **Salvar impressora**. Autorize a conexão local se o OrcaSlicer pedir.
3. Troque de máquina em **Impressoras**. O painel visível consulta o estado a cada 15 segundos. Se houver erro, confira a conexão e use **Atualizar**. **Remover impressora** apaga a entrada e as credenciais salvas.

Para mudar o nome, use **Editar impressora**. Deixe os campos de conexão vazios para manter o endereço e as credenciais. Se trocar de máquina ou alterar o código, ative os comandos de novo.

## Acompanhar a impressão

- Confira a camada, o tempo decorrido, a estimativa restante e as temperaturas de cada ferramenta. O gráfico guarda até 30 minutos de leituras com o painel ativo.
- Use **Listar arquivos** para pesquisar os nomes salvos na impressora. Alguns modelos informam a duração estimada, o peso do filamento, a quantidade de ferramentas e o uso da estação. A lista é somente para leitura.
- Use **Ler filamentos do projeto** para comparar os materiais e as cores do OrcaSlicer com os da estação. Repita após mudar o projeto. O plugin preserva os perfis e a atribuição dos slots. [Detalhes da comparação](docs/project.md).

## Aba Dispositivo

O painel funciona de forma independente, com temas claro e escuro. Se você só precisa do painel, mantenha o método de envio atual.

Para usar a aba **Dispositivo** no OrcaSlicer 2.5.4, siga estas etapas.

1. Em **Preferências**, abra **Desenvolvedor** e procure **Recursos Experimentais**. A opção **Usar agentes de impressora em vez de hosts de impressão** muda o envio para todas as impressoras, exceto as da Bambu Lab. Ative-a somente se quiser essa mudança.
2. Edite uma cópia do perfil da impressora no modo avançado. Em **Informações básicas**, na seção **Avançado**, abra **Agente de Impressora** e escolha **Flashforge Control LAN**. Salve a cópia.
3. Selecione a impressora em **Dispositivo**. Confira se o nome é o mesmo no painel do plugin e nessa aba. Para desfazer o teste, volte ao perfil original e restaure a opção anterior em **Preferências**.

O plugin não varre a rede, altera perfis, envia arquivos nem inicia impressões. Veja a [comparação com outros plugins](docs/device.md) e os [limites por firmware](docs/compatibility.md).

O agente informa os slots do IFS da AD5X ou da estação de materiais da série Creator 5 para a [sincronização manual de filamentos](docs/device.md#filament-sync). Ao usar **Sincronizar lista de filamentos do AMS**, confira cada posição, cor e perfil antes de fatiar. O fatiador pode atribuir um perfil padrão a um slot vazio ou desconhecido.

## Câmera

**Obter imagem da câmera** solicita um único quadro JPEG em `http://<ip-privado>:8080/?action=stream`. A leitura termina no primeiro quadro, no limite de 1 MiB ou ao esgotar o prazo. O modelo e o firmware precisam oferecer o fluxo MJPEG local. Ative **Atualizar imagens com o painel visível** para obter uma imagem a cada atualização bem-sucedida. Ocultar a página ou trocar de trabalho desativa essa opção.

## Comandos e segurança

Pausa, retomada e cancelamento começam desativados. Em **Controles da impressora**, marque **Ativar comandos para esta impressora** apenas quando puder conferir a máquina. Confirme o nome, o arquivo e o estado. A confirmação vale uma vez por 30 segundos. O plugin consulta a impressora de novo e recusa a operação se a máquina, o modelo, o arquivo ou o estado mudarem. Também recusa se faltarem os contadores de duração e progresso ou se algum deles diminuir.

A API usa `jobID` vazio. Um trabalho pode mudar depois da última consulta. Dados antigos ou uma nova impressão do mesmo arquivo com contadores já iguais ou maiores podem passar despercebidos. Não há repetição automática. Se a resposta for incerta, confira a impressora antes de tentar novamente.

Use uma rede de confiança. O número de série e o código ficam no armazenamento privado do plugin, com acesso restrito ao usuário quando o sistema permite. A impressora recebe esses dados por HTTP sem criptografia. O plugin rejeita endereços públicos e redirecionamentos e ignora os proxies do sistema. Não pesquisa a rede nem envia credenciais para a câmera ou a nuvem.

[Referências de protocolo e créditos](README.md#protocol-and-credits)

## 🧩 Mais plugins do bloodf

| | Plugin | O que faz | |
|:-:|---|---|---|
| <img src="https://raw.githubusercontent.com/bloodf/orca_organizer/main/assets/orca-cloud/orca_organizer-tile.png" alt="Ícone do Organizer" width="40"> | 🧩 [Organizer](https://github.com/bloodf/orca_organizer) | Organize as peças pelo contorno real e encha a mesa com mais cópias. | [Instalar](https://cloud.orcaslicer.com/p/5bf381fd42d4) |
| <img src="https://raw.githubusercontent.com/bloodf/embedder/main/assets/orca-cloud/embedder-tile.png" alt="Ícone do Embedder" width="40"> | 🧲 [Embedder](https://github.com/bloodf/embedder) | Bolsos para ímãs e NFC, com a pausa na camada certa. | [Instalar](https://cloud.orcaslicer.com/p/58222d4f9e52) |
| <img src="https://raw.githubusercontent.com/bloodf/orca_print_calculator/main/assets/orca-cloud/orca_print_calculator-tile.png" alt="Ícone do Print Calculator" width="40"> | 💰 [Print Calculator](https://github.com/bloodf/orca_print_calculator) | Preço de cada mesa: filamento, energia, mão de obra, taxas e margem. | [Instalar](https://cloud.orcaslicer.com/p/521c07cf6de2) |
| <img src="https://raw.githubusercontent.com/bloodf/spooler/main/assets/orca-cloud/spooler-tile.png" alt="Ícone do Spooler" width="40"> | 🧵 [Spooler](https://github.com/bloodf/spooler) | Seu estoque do Spoolman dentro do OrcaSlicer, com o que resta em cada bobina. | [Instalar](https://cloud.orcaslicer.com/p/50c35dcbd6f3) |
| <img src="https://raw.githubusercontent.com/bloodf/kobracontrol/main/assets/orca-cloud/kobracontrol-tile.png" alt="Ícone do Kobra Control" width="40"> | 🟣 [Kobra Control](https://github.com/bloodf/kobracontrol) | Controle sua impressora Anycubic pelo OrcaSlicer, na rede local ou pela Anycubic Cloud. | [Instalar](https://cloud.orcaslicer.com/p/59c786285255) |
| <img src="https://raw.githubusercontent.com/bloodf/u1control/main/assets/orca-cloud/u1control-tile.png" alt="Ícone do U1 Control" width="40"> | 🔵 [U1 Control](https://github.com/bloodf/u1control) | Controle a Snapmaker U1 pelo OrcaSlicer: cabeças, câmera, arquivos. | [Instalar](https://cloud.orcaslicer.com/p/55b8c347d443) |
| <img src="assets/orca-cloud/flashforgecontrol-tile.png" alt="Ícone do Flashforge Control" width="40"> | 🟠 **Flashforge Control** · você está aqui | Acompanhe impressões, temperaturas e filamentos de uma Flashforge pela rede local. | |
| <img src="https://raw.githubusercontent.com/bloodf/crealitycontrol/main/assets/orca-cloud/crealitycontrol-tile.png" alt="Ícone do Creality Control" width="40"> | 🟢 [Creality Control](https://github.com/bloodf/crealitycontrol) | Acompanhe impressões na Creality e confira o CFS em firmwares compatíveis. | [Código](https://github.com/bloodf/crealitycontrol/tree/main) |

Cada plugin funciona sozinho. Flashforge Control e Creality Control estão disponíveis como código-fonte.

## Licença e autoria

GPL-3.0-only. [Licença](LICENSE) e [créditos de terceiros](NOTICE.md).

Ao redistribuir código, preserve os avisos exigidos pela licença. Identifique e date as alterações e forneça o código-fonte correspondente quando exigido. Isso também vale para adaptações com IA. Se a ideia inspirou um trabalho independente, agradeço o crédito “Inspirado no [Flashforge Control](https://github.com/bloodf/flashforgecontrol), de bloodf”. O crédito por inspiração é voluntário. Veja [AGENTS.md](AGENTS.md).
