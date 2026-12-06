# Como contribuir

## Fluxo
1. Ninguém envia direto para a `main`. Crie uma branch, abra um pull request.
2. O CI roda a sintaxe e os autotestes em Python 3.9, 3.10 e 3.13. Só entra com tudo verde.
3. O PR entra por **squash**: o título do PR vira a mensagem do commit na `main`.

## Título do PR (Conventional Commits)
`tipo: descrição curta no imperativo`. O título decide o número da próxima versão e o que aparece no `CHANGELOG.md`.

| Tipo | Quando usar | Efeito na versão |
|---|---|---|
| `fix:` | corrige um erro | patch (0.1.0 → 0.1.1) |
| `feat:` | funcionalidade nova | minor (0.1.0 → 0.2.0; antes da 1.0.0, patch) |
| `feat!:` / `fix!:` | quebra quem já usa | major (antes da 1.0.0, minor) |
| `docs:` `test:` `ci:` `chore:` `refactor:` | não muda o que o usuário recebe | nenhuma |

Mudança que quebra: explique no PR o que o usuário precisa fazer ao atualizar.

## Rodar os testes
```bash
python3 -m py_compile scripts/*.py && bash -n scripts/commit_memoria.sh
python3 scripts/guarda.py --autoteste
python3 scripts/memoria.py --autoteste
python3 scripts/quadro.py --autoteste
python3 scripts/quadro_local.py --autoteste
```
Lógica nova em script entra com caso novo no autoteste do próprio script. Só biblioteca padrão.

## Releases
Automáticas, pelo [release-please](https://github.com/googleapis/release-please): a cada mudança na `main` ele mantém aberto um PR "release" com o número da próxima versão e o `CHANGELOG.md`. Aceitar esse PR cria a tag `vX.Y.Z` e a release no GitHub. Não edite `version.txt`, `CHANGELOG.md` nem crie tags à mão.

O PR de release é aberto por um robô, e o GitHub não roda o CI em PR de robô: antes de aceitar, feche e reabra o PR para o CI rodar.
