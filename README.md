# iPee Modelador — servidor MCP

Crie modelos 3D para jogos conversando com um assistente compatível com [MCP](https://modelcontextprotocol.io) (Claude, ChatGPT, Gemini, Grok, Cursor, VS Code e outros): personagens com esqueleto e animações, animais, árvores, mapas, construções, veículos, armas e qualquer peça livre. Tudo sai em GLB com texturas, pronto para Unity, Unreal, Godot, Blender e iPee Engine.

> "Crie um soldado com colete e fuzil, uma onça e um mapa de ilha de 300 metros, confira para celular e me mande o GLB."

## Usar em qualquer IA

Adicione um conector com este endereço, sem login:

```
https://ipee-modelador-mcp.onrender.com/mcp
```

A IA cria os modelos, mostra imagens e entrega um link para baixar o arquivo.

### Com o aplicativo aberto

1. No iPee Modelador, toque no ícone de **IA** e ligue **Ligação ao vivo**.
2. Copie o **Seu endereço pessoal**, que tem esta forma: `https://ipee-modelador-mcp.onrender.com/c/SUA-CHAVE/mcp`
3. Adicione-o como conector na sua IA. O que ela criar aparece no aplicativo, e o que você mudar no aplicativo chega a ela.

O endereço pessoal é secreto: quem o tiver pode ver e mudar o projeto aberto. **Trocar minha chave** cria outro, e o antigo deixa de funcionar.

| IA | Onde adicionar |
| --- | --- |
| Claude | Configurações › Conectores › Adicionar conector personalizado |
| ChatGPT | No site: Configurações › Conectores (modo de desenvolvedor), autenticação "nenhuma" |
| Grok | [grok.com/connectors](https://grok.com/connectors) › New Connector › Custom |
| Mistral (Le Chat) | Connectors › Add › Custom MCP Connector |
| Perplexity | Configurações › Connectors › Custom connector › Remote |
| Cursor, VS Code, Gemini CLI e outros | Configuração MCP, transporte HTTP |

Os menus e os planos que liberam conectores próprios mudam com frequência; se a opção não aparecer, veja a ajuda da sua IA.

**IA sem suporte a MCP:** as mesmas ferramentas existem como API comum, descrita em [`/openapi.json`](https://ipee-modelador-mcp.onrender.com/openapi.json): `POST /api/<ferramenta>` com os parâmetros em JSON.

## Instalar no computador

Requer [Node.js 20+](https://nodejs.org) e [Git](https://git-scm.com). Não precisa de chave nem de conta. Os arquivos exportados ficam em `iPee-Modelador`, na sua pasta de usuário.

```json
{
  "mcpServers": {
    "ipee-modelador": {
      "command": "npx",
      "args": ["-y", "github:peeDeveloper/ipee-modelador-mcp"]
    }
  }
}
```

**Claude Code:** `claude mcp add ipee-modelador -- npx -y github:peeDeveloper/ipee-modelador-mcp`

## Ferramentas

| Ferramenta | O que faz |
| --- | --- |
| `consultar` | Opções de cada tipo de modelo, materiais e limites por jogo |
| `criar_projeto`, `ver_projeto` | Começa um projeto e lista os objetos |
| `criar_personagem`, `criar_animal`, `criar_planta`, `criar_mapa`, `criar_construcao`, `criar_veiculo`, `criar_arma`, `criar_pedra` | Modelos prontos e ajustáveis |
| `modelar` | Peça livre: formas, cortes, torneado, extrusão, massa orgânica e malha por vértices |
| `alterar`, `pintar`, `duplicar`, `remover` | Edição dos objetos |
| `acabamento` | Assa na malha leve a cor, o relevo e as sombras da versão ultra, com o Blender ou o motor rápido |
| `ver_modelo` | Imagem de um ou mais ângulos |
| `verificar` | Triângulos, materiais, malha e escala conforme o jogo, com conserto automático |
| `exportar` | GLB, OBJ, STL ou projeto do aplicativo |

## Blender

`acabamento` melhora um modelo pronto sem aumentar os triângulos: o detalhe da versão ultra vai para as texturas (cor, relevo, rugosidade, metal e sombra). O Blender também arredonda as quinas e gasta as bordas.

- **Na nuvem:** funciona sem instalar nada. O serviço em [`blender/`](blender) roda o Blender 5.3 no plano gratuito do Render, com texturas de 1024 px; cada modelo leva de 4 a 8 minutos, um por vez.
- **No computador:** com o Blender 5 instalado, o servidor local o encontra sozinho e termina em menos de um minuto. Se ele estiver em outra pasta, informe o caminho na variável `BLENDER`.
- **Motor rápido:** `"motor": "rapido"` dispensa o Blender. É também o que o aplicativo usa sem internet e a reserva quando o Blender não responde.

A malha é desdobrada pelo [xatlas](https://github.com/jpcy/xatlas) e os cortes de `modelar` usam o [Manifold](https://github.com/elalish/manifold), que mantém os sólidos sempre fechados.

## Hospedar o seu

[Publique no Render](https://render.com/deploy?repo=https://github.com/peeDeveloper/ipee-modelador-mcp) (há plano gratuito) ou em qualquer hospedagem com Node.js, usando `npm start`, e informe o endereço em **Outro servidor**, na mesma tela do aplicativo.

No plano gratuito, o servidor dorme após cerca de 15 minutos sem uso, demora cerca de 1 minuto para acordar e perde os projetos em memória; baixe os arquivos logo depois de exportar. O aplicativo reenvia o projeto ao se reconectar. Projetos e links de download duram até 24 horas.

O `render.yaml` cria dois serviços: o servidor MCP e o do Blender (`blender/Dockerfile`). Em outra hospedagem, informe o endereço do segundo na variável `BLENDER_URL`; `LADO_MAX` e `IPEE_FIOS` limitam o tamanho das texturas e os núcleos usados.

Licença MIT. Origem dos recursos em [CREDITOS.md](CREDITOS.md).
