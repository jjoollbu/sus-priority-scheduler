# Ordem de implementação — Marco 1 (branches e PRs)

O código do Marco 1 já está pronto e verificado localmente, mas ainda **sem commits**. Este guia diz como levar cada parte para o repositório da equipe em PRs pequenos, na ordem certa e seguindo o [BOAS_PRATICAS.md](BOAS_PRATICAS.md) (GitHub Flow, prefixos `feat/`, `test/`, `docs/`, `chore/`).

Estado verificado localmente (Python 3.12, `.venv`):

- `pytest`: 84 testes passando (unitários, cenários e integração com SQLite)
- `ruff check .` e `ruff format --check .`: sem erros
- `python scripts/demo_starvation.py`: T1 (fila com 33) e T2 (Azul atendido às 20:00 após 720 min)
- `python scripts/demo_plantao.py`: plantão de 24 h com consulta sorteada entre 5 e 15 min; sem aging, só **10 de 50** Azuis atendidos (maior espera 19h19); com aging, 30 de 50 (maior espera 8h21)
- `streamlit run app/main.py`: sobe sem erros, grava em `dados/triagem.db`, e o `logs.sql` exportado recria o plantão num banco vazio (168 pacientes, 370 eventos e 144 atendimentos conferidos)

---

## Visão geral

| PR  | Branch                           | Commit sugerido                                                                      | Área / responsável      | Depende de |
| --- | -------------------------------- | ------------------------------------------------------------------------------------ | ----------------------- | ---------- |
| 0   | `chore/prepara-pacotes-nucleo`   | `chore: prepara pacotes do nucleo`                                                   | Arquitetura             | —          |
| 1   | `feat/config-enums-excecoes`     | `feat: adiciona configuracao, enums e excecoes do dominio`                           | Regras e serviços       | PR 0       |
| 2   | `feat/paciente-relogios`         | `feat: adiciona paciente, relogios, evento e atendimento`                            | Arquitetura e modelagem | PR 1       |
| 3   | `feat/fila-prioridade-politicas` | `feat: adiciona fila de prioridade e politicas de fairness`                          | Algoritmo e estruturas  | PR 2       |
| 4   | `feat/simulador-plantao`         | `feat: adiciona simulador de plantao com fluxo de chegadas e atendimentos`           | Algoritmo e estruturas  | PR 3       |
| 5   | `feat/persistencia-sqlite`       | `feat: adiciona schema sql, repositorio sqlite e exportador do logs.sql`             | Banco de dados          | PR 4       |
| 6   | `test/dominio-fila-cenarios`     | `test: adiciona testes do dominio, da fila, do plantao, do banco e cenarios T1 a T4` | Testes e documentação   | PR 5       |
| 7   | `feat/tela-fila-atendimento`     | `feat: adiciona tela do plantao gravando no banco`                                   | Interface Streamlit     | PR 5       |
| 8   | `docs/referencia-marco1`         | `docs: adiciona referencia de arguicao e ordem de implementacao`                     | Testes e documentação   | PRs 0–7    |

Os PRs 6 e 7 dependem só do PR 5 e podem ser abertos em paralelo, porque não mexem nos mesmos arquivos.

```text
PR0 ─► PR1 ─► PR2 ─► PR3 ─► PR4 ─► PR5 ─┬─► PR6 ─┐
                                        └─► PR7 ─┴─► PR8
```

---

## PR 0 — `chore/prepara-pacotes-nucleo`

**Arquivos**

- [pyproject.toml](../pyproject.toml) (alterado): `[build-system]`, `[project]` com `streamlit>=1.50` e `pandas>=2.2`, extras `dev = ["pytest>=8", "ruff>=0.6"]`, `[tool.setuptools.packages.find] where = ["src"]` e `pythonpath = ["src"]` no pytest.
- [.gitignore](../.gitignore) (alterado): ignora `dados/` e os arquivos `*.db-wal` e `*.db-shm` do SQLite.
- [src/triagem/dominio/\_\_init\_\_.py](../src/triagem/dominio/__init__.py) (novo, vazio)
- [src/triagem/fila/\_\_init\_\_.py](../src/triagem/fila/__init__.py) (novo, vazio)

**Como testar:** `pip install -e ".[dev]"` instala sem erro.

## PR 1 — `feat/config-enums-excecoes`

**Arquivos**

- [src/triagem/config.py](../src/triagem/config.py): `SLA_MINUTOS`, `FATOR_AGING`, `PISO_AGING`, os limites do sorteio da consulta `CONSULTA_MIN_MINUTOS` e `CONSULTA_MAX_MINUTOS` (5 e 15) e os caminhos `CAMINHO_SCHEMA` e `CAMINHO_BANCO`
- [src/triagem/dominio/enums.py](../src/triagem/dominio/enums.py): `ClassificacaoRisco` (`nivel`, `cor`, `sla_minutos`, `from_cor`, `from_nivel`), `TipoEvento` e a validação do SLA ao importar
- [src/triagem/dominio/excecoes.py](../src/triagem/dominio/excecoes.py): `ErroTriagem` e as três exceções filhas

**Como testar:** `python -c "from triagem.dominio.enums import ClassificacaoRisco as C; print(C.from_cor(' azul ').sla_minutos)"` imprime `240`.

## PR 2 — `feat/paciente-relogios`

**Arquivos**

- [src/triagem/dominio/paciente.py](../src/triagem/dominio/paciente.py): `Paciente` com validação, propriedades só de leitura, `tempo_espera`, `limite_sla` e `sla_estourado`
- [src/triagem/dominio/relogio.py](../src/triagem/dominio/relogio.py): `Relogio` (ABC), `RelogioSimulado` e `RelogioSistema`
- [src/triagem/dominio/evento.py](../src/triagem/dominio/evento.py): `EventoFila` (imutável: tipo, instante, paciente, nível efetivo, detalhes e fila por cor logo após o evento)
- [src/triagem/dominio/atendimento.py](../src/triagem/dominio/atendimento.py): `Atendimento` (imutável: paciente, início, espera, nível efetivo, médico, duração sorteada, `fim` e `dentro_do_sla`)

## PR 3 — `feat/fila-prioridade-politicas` ⭐ núcleo da nota

**Arquivos**

- [src/triagem/fila/politicas.py](../src/triagem/fila/politicas.py): `PoliticaFairness`, `PoliticaSemAging` e `PoliticaAging` (cada uma com `nome`, gravado no banco)
- [src/triagem/fila/fila_prioridade.py](../src/triagem/fila/fila_prioridade.py): `FilaPrioridade` (5 `deque` e `set` de ids) e `validar_insercao`, que valida sem alterar nada, para ser chamada antes do commit
- [src/triagem/fila/cenario_starvation.py](../src/triagem/fila/cenario_starvation.py): `simular_starvation`, `ResultadoCenario` e `montar_fila_inicial` (1 Azul contra Laranjas)
- [scripts/demo_starvation.py](../scripts/demo_starvation.py): demo T1/T2 com `--horas`

**Como testar:** `python scripts/demo_starvation.py` mostra T1 com 33 pacientes e T2 com o Azul atendido às 20:00 após 720 min.

## PR 4 — `feat/simulador-plantao` ⭐ mostra o problema com muitos pacientes

**Arquivos**

- [src/triagem/fila/plantao.py](../src/triagem/fila/plantao.py):
  - `ConfigPlantao`: demanda, médicos, proporção de cores e semente. A duração da consulta **não é escolhida**: cada consulta é sorteada entre 5 e 15 min (média 10). Os limites `consulta_min`/`consulta_max` só existem para os testes fixarem uma duração exata.
  - `RegistroPlantao`: porta abstrata de gravação. O simulador não conhece SQL; quem grava é a persistência (PR 5).
  - `SimuladorPlantao`: avança minuto a minuto, sorteia chegadas e faz os médicos chamarem. Gera os eventos `ENTRADA`, `PROMOCAO_AGING`, `ATRASO_SLA` e `ATENDIMENTO` e **só altera a fila depois que o registro gravou**.
  - Também: `Amostra`, `ResumoCor` e `rodar_plantao`.
- [scripts/demo_plantao.py](../scripts/demo_plantao.py): relatório com e sem aging lado a lado, com a história de um paciente Azul e a evolução da espera.

**Como testar:**
- `python scripts/demo_plantao.py`: sem aging, 10 de 50 Azuis atendidos (40 nunca chamados); com aging, 30.
- `python scripts/demo_plantao.py --chegadas 10`: sem sobrecarga, o problema some.

## PR 5 — `feat/persistencia-sqlite` ⭐ banco de dados

**Arquivos**

- [sql/schema.sql](../sql/schema.sql): só DDL.
  - Tabelas `classificacao`, `plantao`, `paciente`, `evento_fila` e `atendimento`, com chaves estrangeiras e `CHECK`s (cores 1–5, idade 0–130, tipos de evento, total = soma das cores, consulta mínima ≤ máxima). O plantão guarda a faixa do sorteio (`consulta_min_minutos`, `consulta_max_minutos`) e cada atendimento guarda a duração sorteada (`duracao_min`).
  - *Triggers* que bloqueiam `UPDATE` e `DELETE` em `evento_fila` e `atendimento` (histórico append-only).
  - O `sql/.gitkeep` pode ser apagado neste PR.
- [src/triagem/persistencia/\_\_init\_\_.py](../src/triagem/persistencia/__init__.py) (vazio)
- [src/triagem/persistencia/conexao.py](../src/triagem/persistencia/conexao.py): `abrir_conexao`, que aplica o `schema.sql`, liga as chaves estrangeiras, usa WAL e preenche o catálogo de cores a partir de `config.py`.
- [src/triagem/persistencia/repositorio.py](../src/triagem/persistencia/repositorio.py):
  - `RepositorioPlantao` implementa `RegistroPlantao`, com uma transação por acontecimento (`with conexao:` faz commit ou rollback).
  - Consultas `listar_plantoes`, `eventos`, `atendimentos` e `buscar_pacientes`.
- [src/triagem/persistencia/exportador_sql.py](../src/triagem/persistencia/exportador_sql.py): `exportar_logs`, que gera o `logs.sql` (catálogo → plantões → pacientes → eventos → atendimentos, dentro de `BEGIN`/`COMMIT`).

**Como testar:** `pytest tests/integration -v` (depois do PR 6). Ou, à mão:

```bash
python -c "from triagem.persistencia.conexao import abrir_conexao; c = abrir_conexao(); print([r[0] for r in c.execute('select cor from classificacao')])"
```

## PR 6 — `test/dominio-fila-cenarios`

**Arquivos**

- [tests/unit/test_dominio.py](../tests/unit/test_dominio.py)
- [tests/unit/test_fila.py](../tests/unit/test_fila.py)
- [tests/unit/test_plantao.py](../tests/unit/test_plantao.py)
- [tests/cenarios/test_starvation.py](../tests/cenarios/test_starvation.py): T1 e T2 (1 Azul contra Laranjas)
- [tests/cenarios/test_plantao_starvation.py](../tests/cenarios/test_plantao_starvation.py): T3 (plantão de 24 h sem aging: a grande maioria dos Azuis nunca é atendida) e T4 (com aging: Azuis atendidos e espera limitada)
- [tests/integration/test_persistencia.py](../tests/integration/test_persistencia.py): banco em memória. Cobre:
  - schema e catálogo; memória e banco com as mesmas contagens;
  - **a trilha do Azul idêntica à seção 10 das regras de negócio**;
  - triggers append-only;
  - commit antes da memória (se o banco falha, a fila não muda);
  - `logs.sql` recriando o histórico num banco vazio.

**Como testar:** `pytest` passa os 84 testes. Para ver só o banco: `pytest tests/integration -v`.

## PR 7 — `feat/tela-fila-atendimento`

**Arquivos**

- [app/main.py](../app/main.py): uma página só, com o plantão, gravando no banco.
  - **Barra lateral:** demanda, médicos e semente (a duração da consulta é sorteada, e a barra só informa a faixa de 5 a 15 min); o aviso de sobrecarga; o toggle de aging; as chegadas automáticas; os botões "Reiniciar plantão" e "Carregar cenário de starvation". Reiniciar ou mudar a regra cria um **plantão novo** no banco; os antigos continuam gravados.
  - **Página:** relógio; cartões por cor; a fila na ordem de chamada; o gráfico da espera; **últimos acontecimentos e atendidos, lidos do banco** (os atendidos mostram a duração sorteada de cada consulta).
  - **Seção "Banco de dados e auditoria":** os plantões gravados; a busca de paciente por número ou nome com a trilha completa; o botão **Exportar logs.sql**.
  - **Colunas da fila:** Ordem, Paciente, Classificação, Prioridade atual (⬆️ quando promovido), Espera, Situação, Prazo usado (barra em %) e Chegou às.

O arquivo `app/.gitkeep` pode ser apagado neste PR, pois a pasta deixa de estar vazia.

**Como testar:** `streamlit run app/main.py` e depois:

1. **Sem aging**, parâmetros padrão: clique em +12 horas. O cartão Azul mostra 16 esperando, o mais antigo há 8h22; na fila, os Azuis aparecem como "⚠️ Atrasado" acima de 200% do prazo, e no gráfico a linha Azul sobe quase sem parar (só cai quando, por acaso, sobra um médico livre). Em "Todos os atendidos", a coluna Consulta mostra durações diferentes.
2. Em "Banco de dados e auditoria", busque `82`: a trilha do João mostra "Entrada 12:41" e "Prazo estourado 16:41", e nenhum atendimento.
3. Ligue o **aging** (cria um plantão novo; o anterior continua na lista) e clique em +12 horas: aparecem promovidos com fundo amarelo e "⬆️ 4 (era 5)". A trilha do João passa a ter "Promoção (aging)" às 16:41 e "Atendimento" às 19:27.
4. Clique em **Exportar logs.sql**. O teste `test_logs_recriam_o_historico_em_banco_vazio` prova que o arquivo recria o plantão num banco vazio; para conferir à mão, abra o `.sql` num visualizador de SQLite (ex.: DB Browser for SQLite) depois de executar o `sql/schema.sql`.

## PR 8 — `docs/referencia-marco1`

**Arquivos**

- [docs/REFERENCIA_MARCO1.md](REFERENCIA_MARCO1.md): arquivo → área → 3 perguntas de arguição com resposta
- [docs/ORDEM_IMPLEMENTACAO.md](ORDEM_IMPLEMENTACAO.md): este guia

---

## Como transformar o código local em PRs

Os arquivos novos estão como *untracked*, por isso continuam na pasta quando você troca de branch. Para cada PR, na ordem:

```bash
git switch main
git pull origin main
git switch -c chore/prepara-pacotes-nucleo
git add pyproject.toml .gitignore src/triagem/dominio/__init__.py src/triagem/fila/__init__.py
git commit -m "chore: prepara pacotes do nucleo"
git push -u origin chore/prepara-pacotes-nucleo
```

Abra o PR usando o template de `.github/pull_request_template.md`, espere a revisão e o merge e repita com a próxima branch, adicionando só os arquivos listados no PR correspondente. Antes de cada commit, confira `git status` e `git diff --staged`. **Nunca adicione a pasta `dados/`**: ela é o banco local de cada um e já está no `.gitignore`.

> Para não esperar cada merge, dá para criar a branch seguinte a partir da anterior (PRs empilhados) e abrir o PR com *base* na branch anterior. Depois do merge, mude a base para `main` no GitHub.

Observação: os PRs 1–5 entram sem testes; eles chegam todos no PR 6. Se a equipe preferir que cada PR traga os próprios testes, mova:
- `test_dominio.py` para o PR 2;
- `test_fila.py` e `test_starvation.py` para o PR 3;
- `test_plantao.py` e `test_plantao_starvation.py` para o PR 4;
- `test_persistencia.py` para o PR 5.

### Ambiente de cada integrante

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

O SQLite já vem com o Python: não há nada para instalar. O banco `dados/triagem.db` é criado na primeira vez que a tela abre.

---

## Decisões tomadas além do plano original (explicar na revisão)

| Arquivo | Decisão | Motivo |
|---|---|---|
| `plantao.py`, `demo_plantao.py`, `test_plantao*.py` | Simulador de plantão (não previsto no plano original) | O cenário de 1 Azul contra Laranjas é abstrato demais. Com chegadas de todas as cores, vários médicos e centenas de pacientes, a starvation aparece como acontece numa UPA lotada. |
| `plantao.py` | Chegadas sorteadas com `random.Random(semente)` | Dão aparência realista e continuam reprodutíveis; o sorteio não interfere no atendimento, então as duas políticas recebem os mesmos pacientes. |
| `plantao.py` | Padrão de 15 chegadas/h para capacidade de 12/h | É a sobrecarga que torna a starvation visível; com 10/h o problema some, e isso também é demonstrado. |
| `plantao.py`, `app/main.py` | Duração da consulta sorteada (5 a 15 min, uniforme) e não configurável na tela | Feedback do professor: na vida real a consulta não tem tempo fixo. A média de 10 min mantém a capacidade de 12/h. O sorteio usa um gerador separado (`random.Random(f"consulta-{semente}")`): a n-ésima consulta dura o mesmo com ou sem aging e os sorteios de chegada não mudam, então a comparação continua justa. |
| `schema.sql`, `persistencia/` | Banco implementado neste marco (o plano previa só a fila em memória) | Pedido da equipe. Segue as regras de negócio (seções 6, 7, 9 e 10) e a arquitetura (seção 8): fila em memória, cada mudança gravada antes, histórico append-only e `logs.sql` reexecutável. |
| `plantao.py`, `repositorio.py` | Porta `RegistroPlantao` (ABC) em vez de o simulador importar SQLite | Mantém a regra "domínio e fila não importam SQL"; os testes rodam sem banco e o banco pode ser trocado sem mexer no simulador. |
| `schema.sql` | Tabela `plantao` e chave `(plantao_id, id)` para pacientes | Reiniciar a simulação não pode apagar o histórico (append-only); cada execução vira um plantão novo, com a regra da fila usada. |
| `plantao.py` | O simulador ainda não usa os serviços (`SimulacaoService`, `AtendimentoService`) da arquitetura | Ficam para o próximo marco; a ordem "grava → commit → muda a memória" já é a que esses serviços terão. A remoção (`REMOCAO`) também fica para depois. |
| `pyproject.toml` | `streamlit>=1.50` em vez de `>=1.37` | O Streamlit atual marca `use_container_width` como obsoleto (remoção prevista); a tela usa `width="stretch"`, que exige versão recente. |
| `fila_prioridade.py` | `inserir` recusa um paciente cuja `(chegada, id)` seja anterior à do último da mesma cor | Protege a invariante que justifica olhar só as cabeças das filas no `proximo`. |
| `politicas.py` | `PoliticaAging` devolve o nível original para quem já está no piso ou acima dele (Vermelho e Laranja) | Evita dividir pelo SLA 0 do Vermelho e impede que um piso configurado acima de 2 "rebaixe" alguém. |
| `cenario_starvation.py` | `montar_fila_inicial` avança o relógio simulado 5 min entre as chegadas dos Laranjas | Assim nenhum paciente fica com chegada no futuro; o relógio termina em 08:25. |
| `app/main.py` | Tela única do plantão, sem formulário manual e sem aba de comparação | Pedido da equipe: foco no fluxo do plantão. A comparação lado a lado continua em `scripts/demo_plantao.py` e nos testes T3/T4. |
| `app/main.py` | Acessibilidade (WCAG 2.1 AA): cor sempre acompanhada do nome (🔵 Azul), "Situação" e "Prioridade atual" escritas em texto, destaque com contraste de 9,9:1, linhas do gráfico com contraste ≥ 3:1 nos dois temas, tabela alternativa ao gráfico, página declarada como `pt-BR` | Quem não distingue cores ou usa leitor de tela consegue acompanhar a fila. |
