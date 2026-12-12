# Publicar o painel no Streamlit Community Cloud

Esta pasta tem **só** o que a app precisa para correr online:

| Ficheiro / pasta | Para quê |
|---|---|
| `app.py` | ponto de entrada da app |
| `vrpui/` | as 5 vistas e utilitários |
| `app_data/bundle.json` | resultados exportados pelo notebook (distâncias OSRM, gerado a 2026-12-11) |
| `.streamlit/config.toml` | tema claro/escuro |
| `requirements.txt` | bibliotecas Python |
| `packages.txt` | instala o Chromium no servidor (para o botão "Exportar gráfico" em PNG/PDF) |

O notebook **não** é preciso online: a app só lê o `bundle.json`.

## 1. Criar o repositório no GitHub (pelo browser, sem comandos)
1. Entra em https://github.com (cria conta se ainda não tiveres).
2. Canto superior direito: **+ → New repository**. Nome, p.ex. `painel-vrptw-engtd`. Escolhe **Public**. Clica **Create repository**.
3. Na página do repositório vazio, clica **uploading an existing file**.
4. Abre esta pasta `streamlit_cloud` no Explorador do Windows, seleciona **tudo o que está dentro** (incluindo a pasta `.streamlit`) e arrasta para a página.
   - Confirma que aparecem `app.py`, `requirements.txt`, `packages.txt`, `vrpui/…`, `app_data/bundle.json` e `.streamlit/config.toml`.
   - Se a pasta `.streamlit` não aparecer, não é grave: a app funciona na mesma, só com o tema por defeito.
5. Clica **Commit changes**.

## 2. Publicar no Streamlit
1. Entra em https://share.streamlit.io e faz **Continue with GitHub**.
2. **Create app → Deploy a public app from GitHub**.
3. Repository: o que criaste · Branch: `main` · Main file path: `app.py`.
4. (Opcional) Em *App URL* escolhe um nome, p.ex. `painel-vrptw-engtd`.
5. **Deploy**. A primeira instalação demora 2–5 minutos.
6. Copia o link (`https://….streamlit.app`) e envia-o à professora.

## Atualizar os resultados mais tarde
Se voltares a correr o notebook, ele grava um novo `app_data/bundle.json` na pasta principal.
No GitHub, abre a pasta `app_data`, **Add file → Upload files**, arrasta o novo `bundle.json` e faz **Commit**. A app atualiza sozinha em ~1 minuto.

## Notas
- Apps gratuitas "adormecem" após uns dias sem visitas; quem abrir o link vê um botão **"Yes, get this app back up!"** e a app acorda em ~30 s.
- O repositório público fica visível a qualquer pessoa com o link (só tem os resultados, não o notebook nem o enunciado).
