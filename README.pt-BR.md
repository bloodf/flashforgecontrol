# Flashforge Control

[English](README.md) · Português brasileiro

Acompanhe sua Flashforge pela rede local em uma aba do OrcaSlicer. Confira camada, tempo restante, temperaturas e filamentos sem sair do fatiador.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/flashforgecontrol-hero-dark-pt-BR.png">
  <img src="assets/readme/flashforgecontrol-hero-light-pt-BR.png" alt="Flashforge AD5X e painel do Flashforge Control com dados de exemplo" width="100%">
</picture>

[Galeria](assets/orca-cloud) · [Cena editável do Blender](assets/source/ad5x.blend)

Os testes automatizados cobrem o monitoramento, a confirmação de comandos e a integração com o Spooler. [Conte como foi o uso](https://github.com/bloodf/flashforgecontrol/issues) e informe o modelo e a versão do firmware. Omita endereços, credenciais e arquivos pessoais. Confira a impressora pessoalmente antes de ativar os comandos.

[Instale o Flashforge Control pelo Orca Cloud](https://cloud.orcaslicer.com/p/56f58e9e5a45). No OrcaSlicer 2.5.4 ou posterior, abra **Plugins**, atualize a lista e ative o **Flashforge Control**.

## Como gerar e testar o plugin

Use Python 3.12, Node.js 24, npm e Google Chrome. No diretório do repositório, execute os comandos abaixo. Defina `CHROME_PATH` se o Chrome estiver em outro local.

```sh
cd ui
npm ci --ignore-scripts
npm run build
cd ..
python3 scripts/build.py
SPOOLER_SRC=/caminho/para/spooler-v0.48.5 python3 -m unittest discover -s tests -v
```

Para executar o mesmo teste conjunto da CI, aponte `SPOOLER_SRC` para uma cópia do [Spooler v0.48.5](https://github.com/bloodf/spooler/tree/v0.48.5).

No gerenciador de plugins do OrcaSlicer, escolha **Instalar plugin local** e selecione `dist/flashforgecontrol_any.whl`. Ative o plugin e abra **Flashforge Control**. A soma de verificação fica em `dist/SHA256SUMS`. O pacote inclui a interface Vue e as licenças de terceiros. A execução usa a biblioteca padrão do Python e a API do OrcaSlicer.

Os testes automatizados exercitam os protocolos e a interface do OrcaSlicer com respostas simuladas. Consulte o [roteiro de configuração](docs/release.md).

## Conexão

O painel usa a API HTTP local na porta 8898 das famílias Adventurer 5M e 5M Pro, AD5X, Creator 5 e Creator 5 Pro. O firmware determina quais informações e comandos estão disponíveis.

1. Ative o modo de rede local na impressora. Anote o endereço IPv4 privado, o número de série e o código de verificação.
2. Selecione **Adicionar impressora**, preencha os dados e escolha **Salvar impressora**. Autorize a conexão local se o OrcaSlicer pedir.
3. Troque de máquina em **Impressoras**. O painel visível consulta o estado a cada 15 segundos. Se houver erro, confira a conexão e use **Atualizar**. **Remover impressora** apaga a entrada e as credenciais salvas.

Para mudar o nome, use **Editar impressora**. Deixe os campos de conexão vazios para manter o endereço e as credenciais. Se trocar de máquina ou alterar o código, ative os comandos de novo.

Para firmware modificado, escolha **Moonraker / Z-Mod (somente leitura)** ao adicionar a impressora. Informe o IPv4 privado e a porta do Moonraker. Esse modo consulta o Klipper e até 16 posições do Z-Mod. Não oferece câmera, arquivos ou comandos. Veja os [limites da conexão e dos slots](docs/moonraker.md).

## Acompanhar a impressão

- Confira a camada, o tempo decorrido, a estimativa restante e as temperaturas de cada ferramenta. O gráfico guarda até 30 minutos de leituras com o painel ativo.
- A **Previsão de término** usa o horário local e mostra a data quando a impressão passa da meia-noite. Ela desaparece se a leitura expirar ou a impressão parar.
- O firmware original também pode informar o estado da porta, da luz da câmara e a velocidade. O painel não presume a unidade da velocidade nem deduz o bico ativo pelo slot de filamento.
- Com o firmware original, use **Listar arquivos** para pesquisar os nomes salvos na impressora. Alguns modelos informam a duração estimada, o peso do filamento, a quantidade de ferramentas e o uso da estação. A lista é somente para leitura.
- Use **Ler filamentos do projeto** para ver todas as posições da estação com material e cor RGB idênticos aos do projeto. Repita após mudar o projeto. O plugin preserva os perfis e a atribuição dos slots. [Detalhes da comparação](docs/project.md).

## Aba Dispositivo

O painel funciona de forma independente, com temas claro e escuro. Se você só precisa do painel, mantenha o método de envio atual.

Para usar a aba **Dispositivo** no OrcaSlicer 2.5.4, siga estas etapas.

1. Antes de ativar os agentes, selecione uma cópia do perfil e abra **Conexão**. Em **Impressora Física**, preencha **Nome do host, IP ou URL** com o IPv4 privado e a porta salvos no plugin (`IP:porta`). Use `8898` com o firmware original ou a porta salva do Moonraker (normalmente `7125`). Salve a cópia. Pule esta etapa se a impressora já estiver vinculada a este agente.
2. Em **Preferências**, abra **Desenvolvedor** e procure **Recursos Experimentais**. A opção **Usar agentes de impressora em vez de hosts de impressão** muda o envio para todas as impressoras, exceto as da Bambu Lab. Ative-a somente se quiser essa mudança.
3. Edite a cópia no modo avançado. Em **Informações básicas**, na seção **Avançado**, abra **Agente de Impressora** e escolha **Flashforge Control LAN**. Salve a cópia.
4. Selecione a impressora em **Dispositivo**. O OrcaSlicer pode mostrar o endereço no lugar do nome. Confira o IP e a porta no painel do plugin. Para desfazer o teste, volte ao perfil original e restaure a opção anterior em **Preferências**.

O plugin não varre a rede, altera perfis, envia arquivos nem inicia impressões. Veja a [comparação com outros plugins](docs/device.md) e os [limites por firmware](docs/compatibility.md).

O agente informa os slots do IFS da AD5X ou da estação de materiais da série Creator 5 para a [sincronização manual de filamentos](docs/device.md#filament-sync). Ao usar **Sincronizar lista de filamentos do AMS**, confira cada posição, cor e perfil antes de fatiar. O fatiador pode atribuir um perfil padrão a um slot vazio ou desconhecido.

## Bobinas com o Spooler

Com o [Spooler](https://github.com/bloodf/spooler) carregado no mesmo OrcaSlicer, o cartão Materiais mostra o número da bobina, o nome e os gramas restantes ao lado de cada posição cuja bobina tem a localização `<nome da impressora> A<n>` no Spoolman (n = 1–16, o número da própria posição na impressora). **Use um nome único por impressora física em todas as janelas do OrcaSlicer, plugins e no Spoolman. A malha local não detecta duplicatas em outros processos.** O Flashforge Control apenas lê o estoque do Spooler. Ele nunca escreve no Spoolman, nunca vincula bobinas e nunca registra consumo. Quando a estação está ocupada, o estoque tem mais de 2 minutos, há dados conflitantes ou qualquer incerteza, a posição fica sem bobina e a aba Dispositivo mantém o perfil genérico. A impressora não informa a identificação da bobina, então duas bobinas do mesmo material e de cor parecida trocadas de posição parecem iguais: confira-as na impressora depois de mover bobinas. Sem o Spooler, todo o resto funciona como antes. Sem a fila da interface, a aba Dispositivo usa perfis genéricos. Veja [como funciona e seus limites](docs/spooler.md) (em inglês, com os textos em português).

## Câmera

**Obter imagem da câmera** solicita um único quadro JPEG em `http://<ip-privado>:8080/?action=stream`. A leitura termina no primeiro quadro, no limite de 1 MiB ou ao esgotar o prazo. O modelo e o firmware precisam oferecer o fluxo MJPEG local. Ative **Atualizar imagens com o painel visível** para obter uma imagem a cada atualização bem-sucedida. O painel desativa essa opção ao ficar oculto ou detectar uma troca de trabalho.

Com o firmware original, marque **Prévia mais frequente (a cada 5 segundos)** para reduzir o intervalo de 15 segundos. Selecione **Ampliar prévia da câmera** e pressione Escape para voltar. O painel consulta a impressora depois de cada imagem. A prévia manual mostra a hora da leitura e expira após 30 segundos. Durante a impressão ou pausa, a verificação exige o nome do arquivo e o tempo decorrido. A atualização automática para se a leitura falhar ou se o ID do trabalho mudar ou desaparecer. Sem ID, o painel para se o tempo decorrido permitir um reinício. Se o firmware reutilizar IDs, um reinício pode passar despercebido.

## Comandos e segurança

Pausa, retomada e cancelamento começam desativados. Em **Controles da impressora**, marque **Ativar comandos para esta impressora** apenas quando puder conferir a máquina. Confirme o nome, o arquivo e o estado. A confirmação vale uma vez por 30 segundos. O plugin consulta a impressora de novo e recusa a operação se a máquina, o modelo, o arquivo ou o estado mudarem. Também recusa se faltarem os contadores de duração e progresso ou se algum deles diminuir.

Quando a impressora informar o estado da iluminação, use **Ligar luz da câmara** ou **Desligar luz da câmara**. Confirme a impressora e o estado da luz em até 30 segundos. O plugin verifica o estado antes de enviar o comando e confere o resultado depois. Se o estado não mudar, verifique a impressora antes de tentar de novo.

Quando o firmware informa um identificador estável da execução, ele precisa coincidir nas duas leituras. Sem esse dado, o plugin exige nova preparação se outra impressão do mesmo arquivo couber no intervalo desde o início da preparação. O comando usa `jobID` vazio. O firmware pode devolver dados antigos e o trabalho pode mudar depois da última consulta. Não há repetição automática. Se a resposta for incerta, confira a impressora antes de tentar novamente.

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
| <img src="https://raw.githubusercontent.com/bloodf/crealitycontrol/main/assets/orca-cloud/crealitycontrol-tile.png" alt="Ícone do Creality Control" width="40"> | 🟢 [Creality Control](https://github.com/bloodf/crealitycontrol) | Acompanhe impressões na Creality e confira o CFS em firmwares compatíveis. | [Instalar](https://cloud.orcaslicer.com/p/5074c5e93708) |

Cada plugin funciona sozinho.

## Créditos da integração com o Spooler

- [Orca UI Foundation](https://github.com/bloodf/orca-ui-foundation) v6.1.1: o mesh de plugins vai sem alterações e o cálculo de diferença de cor foi copiado, ambos sob a licença MIT.
- [Kobra Control](https://github.com/bloodf/kobracontrol) e [U1 Control](https://github.com/bloodf/u1control), do bloodf: os leitores do estoque do Spooler foram adaptados. [Creality Control](https://github.com/bloodf/crealitycontrol), do bloodf: a conferência da sessão do Spooler e a releitura do preset a cada `pushall` foram adaptadas para a aba Dispositivo. [Spooler](https://github.com/bloodf/spooler), de Dan J Moore, Heitor Ramon Ribeiro e colaboradores: os formatos publicados são lidos sem alteração, e a busca do preset de sistema de origem de um preset foi adaptada para a aba Dispositivo.
- [copersdann/flashforge-ifs-orca](https://github.com/copersdann/flashforge-ifs-orca), de copersdann (MIT): o texto das etapas da estação foi adaptado para explicar leituras retidas.

## Licença e autoria

GPL-3.0-only. [Licença](LICENSE) e [créditos de terceiros](NOTICE.md).

Ao redistribuir código, preserve os avisos exigidos pela licença. Identifique e date as alterações e forneça o código-fonte correspondente quando exigido. Isso também vale para adaptações com IA. Se a ideia inspirou um trabalho independente, agradeço o crédito “Inspirado no [Flashforge Control](https://github.com/bloodf/flashforgecontrol), de bloodf”. O crédito por inspiração é voluntário. Veja [AGENTS.md](AGENTS.md).
