# Referência para arguição — Marco 1

Cada arquivo do núcleo e da tela, sua área e três perguntas prováveis com resposta curta.

---

## `pyproject.toml` + `__init__.py` dos pacotes — Arquitetura

1. **Por que o código fica em `src/triagem` e não na raiz?**
   O layout `src/` obriga a instalar o pacote (`pip install -e .`) antes de importar. Assim os testes usam o pacote instalado, como em produção, e não arquivos soltos.
2. **Para que serve `pythonpath = ["src"]` no pytest?**
   Permite rodar `pytest` e importar `triagem` mesmo sem instalar o pacote.
3. **Por que `pytest` e `ruff` estão em `dev` e não nas dependências normais?**
   Só quem desenvolve precisa deles; quem roda a aplicação instala apenas `streamlit` e `pandas`.

## `src/triagem/config.py` — Regras e serviços

1. **Por que os SLAs ficam em configuração e não "chumbados" no código?**
   Os tempos mudam entre protocolos e municípios (ex.: o POP do Rio usa 15 min para Laranja). Basta trocar o valor aqui.
2. **O que significa `FATOR_AGING = 1.0`?**
   É o K: o paciente sobe 1 nível a cada K × SLA da sua cor original de espera. Com K = 1, o Azul sobe a cada 240 min.
3. **Por que o piso do aging é 2 (Laranja)?**
   O aging não pode transformar ninguém em emergência (Vermelho). Vermelho é exclusivo de quem chegou grave.

## `src/triagem/dominio/enums.py` — Regras e serviços

1. **Por que usar `Enum` em vez de strings como "azul"?**
   O Enum limita os valores às 5 cores válidas, evita erros de digitação e concentra nível, nome e SLA num só lugar.
2. **Por que validar o SLA ao importar o módulo?**
   O aging divide a espera pelo SLA. SLA 0 nos níveis 2–5 dividiria por zero, então o sistema se recusa a iniciar com configuração inválida.
3. **Como `from_cor(" Laranja ")` funciona?**
   Faz `strip().upper()` e busca pelo nome do membro; cor desconhecida vira `ValueError`.

## `src/triagem/dominio/excecoes.py` — Regras e serviços

1. **Por que criar exceções próprias em vez de usar `ValueError`?**
   Deixam claro *qual* regra falhou, e a tela consegue tratar cada caso (ex.: `FilaVaziaError` → mensagem "fila vazia").
2. **Para que serve a classe base `ErroTriagem`?**
   Permite capturar qualquer erro do domínio com um único `except ErroTriagem`.
3. **Qual a diferença entre `PacienteInvalidoError` e `PacienteNaoEncontradoError`?**
   O primeiro indica dados ruins ou id repetido na inserção; o segundo indica que o id pedido em `remover` não está na fila.

## `src/triagem/dominio/paciente.py` — Arquitetura e modelagem

1. **Por que atributos privados com `@property` só de leitura?**
   Encapsulamento: se alguém trocasse a cor ou a chegada de um paciente já na fila, a ordem das filas FIFO quebraria.
2. **Por que `tempo_espera` usa `max(0, ...)`?**
   Se o "agora" for anterior à chegada, a espera seria negativa, o que não tem sentido; devolvemos 0.
3. **Espera exatamente igual ao SLA é atraso?**
   Não. `sla_estourado` usa `>`; 240 min para um Azul ainda está no prazo, 241 não.

## `src/triagem/dominio/relogio.py` — Arquitetura e modelagem

1. **Por que não usar `datetime.now()` direto?**
   Testes e simulação precisam controlar o tempo. Com a abstração `Relogio`, trocamos o relógio real por um simulado sem mudar o resto do código.
2. **Que princípio de POO aparece aqui?**
   Abstração e polimorfismo: `Relogio` é uma ABC; `RelogioSimulado` e `RelogioSistema` implementam `agora()` cada um do seu jeito.
3. **Por que `avancar` recusa minutos negativos?**
   Voltar no tempo geraria esperas negativas e promoções desfeitas; o tempo da simulação só anda para frente.

## `src/triagem/dominio/evento.py` e `atendimento.py` — Arquitetura e modelagem

1. **Por que `EventoFila` e `Atendimento` são `dataclass(frozen=True)`?**
   São registros históricos: depois de criados, não mudam, exatamente como as linhas do banco, que os *triggers* impedem de alterar.
2. **O que é `contagem_por_cor` no evento?**
   É o estado da fila **logo após** o evento (quantos de cada cor). As regras pedem isso para a auditoria mostrar a "Fila após" em cada linha.
3. **Por que `dentro_do_sla` é uma propriedade e não um campo?**
   Porque é calculado (`espera <= SLA da cor original`); guardar os dois poderia gerar dados contraditórios.

## `src/triagem/fila/politicas.py` — Algoritmo e estruturas

1. **Como o aging é calculado?**
   `promocoes = espera // (K × SLA original)` e `nivel_efetivo = max(piso, nivel - promocoes)`. Vermelho e quem já está no piso não mudam.
2. **Por que a política é uma classe separada da fila (padrão Strategy)?**
   Assim trocamos o comportamento (com ou sem aging) sem alterar a fila. Os testes comparam as duas políticas na mesma fila.
3. **O que `instante_de_promocao` devolve?**
   O instante em que o paciente atinge um nível: `chegada + (nivel_original - alvo) × janela`. Devolve `None` se esse nível estiver abaixo do piso ou se o paciente já estiver nele; sem aging, sempre `None`.

## `src/triagem/fila/fila_prioridade.py` — Algoritmo e estruturas ⭐

1. **Por que 5 `deque` em vez de um heap?**
   Com aging, a prioridade muda com o tempo, e um heap precisaria ser reconstruído. Com uma FIFO por cor, `proximo` compara só as 5 cabeças: O(1).
2. **Por que olhar só as cabeças basta?**
   Dentro de uma cor, quem chegou antes esperou mais. Como o aging depende só da espera e da cor original, a cabeça tem nível efetivo menor ou igual ao de quem está atrás. Por isso `inserir` recusa chegada fora de ordem na mesma cor.
3. **Qual o critério de desempate?**
   A chave é `(nivel_efetivo, chegada, id)`: primeiro o mais urgente, depois quem chegou antes e, por fim, o menor id, para que a ordem seja sempre determinística.

## `src/triagem/fila/cenario_starvation.py` — Algoritmo e estruturas

1. **O que é starvation e como o cenário a provoca?**
   É um paciente nunca ser atendido. Chega 1 Laranja a cada 5 min e atende-se 1 a cada 6 min: a fila de Laranjas só cresce e o Azul nunca é chamado.
2. **Por que a fila final tem 33 pacientes no T1?**
   Em 0..960 min chegam 193 Laranjas e são feitos 161 atendimentos: sobram 32 Laranjas mais o Azul.
3. **Por que o Azul é atendido às 20:00 no T2?**
   Ele sobe de nível aos 240, 480 e 720 min. Às 20:00 (720 min) chega ao piso, nível 2, e empata com os Laranjas. Como chegou antes de todos, é o próximo.

## `src/triagem/fila/plantao.py` — Algoritmo e estruturas ⭐

1. **Qual problema este simulador mostra?**
   Numa UPA com mais chegadas do que atendimentos (padrão: 15/h para 12/h em média), a prioridade estrita deixa os Azuis esperando indefinidamente. Em 24 h, **só 10 dos 50 Azuis** são atendidos sem aging, quase todos depois de 8 a 17 h de espera, quando por acaso sobra um médico; 40 nunca são chamados. Com aging, 30 são atendidos e a maior espera cai de 19h19 para 8h21.
2. **Como funciona um minuto da simulação?**
   (1) registra promoções de aging; (2) sorteia se chega um paciente (probabilidade `chegadas_por_hora / 60`) e de qual cor (pesos de `PROPORCAO_PADRAO`); (3) cada médico livre chama o próximo e fica ocupado por uma duração **sorteada entre 5 e 15 min**; (4) a cada 10 min guarda uma `Amostra` para os gráficos.
3. **Se é sorteado, como a comparação é justa e os testes são estáveis?**
   Há dois geradores com a mesma semente: um para as chegadas (`random.Random(semente)`) e outro só para as durações (`random.Random(f"consulta-{semente}")`). A mesma semente gera sempre os mesmos pacientes, e a n-ésima consulta tem sempre a mesma duração. Por isso, com e sem aging recebem os mesmos pacientes e os médicos ficam livres nos mesmos instantes; só muda **quem** é chamado.

**Pergunta extra provável:** *por que a duração da consulta é sorteada e não um parâmetro da tela?* Foi um feedback do professor: numa UPA real, cada consulta leva um tempo diferente. A duração é uniforme entre 5 e 15 min (média 10), o que mantém a capacidade média de 12/h com 2 médicos. Os limites ficam em `config.py`, e cada atendimento grava a duração sorteada (`duracao_min`) no banco.

**Pergunta extra provável:** *por que um gerador separado para a duração?* Se a duração viesse do mesmo gerador das chegadas, cada consulta consumiria um número e mudaria todas as chegadas seguintes; as duas políticas acabariam recebendo pacientes diferentes. Se a duração fosse do paciente, a política que chama pacientes "mais longos" teria menos capacidade. Com o gerador separado, a comparação continua justa: o teste `test_mesmas_duracoes_nas_duas_simulacoes` garante isso.

**Pergunta extra provável:** *como o simulador grava no banco sem importar SQL?* Ele recebe uma `RegistroPlantao` (classe abstrata, uma "porta") e chama `registrar_entrada`, `registrar_evento` e `registrar_atendimento`. A implementação com SQLite está em `persistencia/repositorio.py`. A ordem é sempre a mesma: **monta o evento → grava (commit) → só então mexe na fila em memória**. Se o banco falhar, a fila não muda.

**Pergunta extra provável:** *o aging resolve a superlotação?* Não. O total de consultas é o mesmo (296 nos dois casos); o aging só reparte a espera para ninguém ficar esquecido. Quem paga são as cores intermediárias: a maior espera do Laranja sobe de 10 para 14 min, a do Amarelo de 31 min para 1h14 e a do Verde de 3h33 para 4h03 (e 17 Verdes a menos são atendidos). É o custo da decisão de desempatar no piso por ordem de chegada (seção 5 das regras de negócio), e vale discutir com o docente se K = 1 é o melhor valor.

## `scripts/demo_plantao.py` — Testes e documentação

1. **O que o relatório mostra?**
   A tabela por cor (atendidos e maior espera, com × sem aging), a história do primeiro Azul que, sem aging, nunca foi chamado (João, nº 82: nunca atendido sem aging; atendido após 6h46 com aging) e a evolução da espera do Azul mais antigo a cada 2 h.
2. **Por que a "maior espera" inclui quem ainda está na fila?**
   Se contasse só os atendidos, a starvation sumiria do relatório: quem nunca é chamado não teria espera registrada (viés de sobrevivência).
3. **Como testar outros cenários?**
   `python scripts/demo_plantao.py --chegadas 10` (sem sobrecarga: o problema some) ou `--medicos 3`, `--horas 48`, `--semente 7`.

## `scripts/demo_starvation.py` — Algoritmo e estruturas

1. **Por que o script não tem classes próprias?**
   Ele só importa de `triagem`: demonstra o mesmo código que os testes e a tela usam, sem duplicação.
2. **Como mudar a duração?**
   `python scripts/demo_starvation.py --horas 24`.
3. **Com 8 horas, o T2 atende o Azul?**
   Não: 8 h = 480 min, e o Azul só chega ao piso aos 720 min. A demo mostra as promoções até ali e "NUNCA foi atendido".

## `tests/unit/test_dominio.py` — Testes e documentação

1. **O que é testado na fronteira do SLA?**
   Azul com 240 min ainda está no prazo e com 241 min está atrasado, o que confirma o uso de `>`.
2. **Por que testar `from_cor(" Laranja ")`?**
   O operador pode digitar com espaços ou maiúsculas; o teste garante a normalização.
3. **Como os testes controlam o tempo?**
   Usam instantes fixos (`INICIO + timedelta`) e `RelogioSimulado`; nada depende do relógio real.

## `tests/unit/test_fila.py` — Testes e documentação

1. **Como se testa o desempate por id?**
   Um Azul (id 1) e um Verde (id 2) chegam juntos; aos 720 min os dois estão no nível 2 com a mesma chegada, então sai o id 1.
2. **Como se demonstra o polimorfismo?**
   A mesma fila com `PoliticaSemAging` e `PoliticaAging` dá ordens diferentes no mesmo instante (Amarelo antigo × Laranja recente).
3. **Por que testar que `aguardando()` devolve uma cópia?**
   Limpar a lista devolvida não pode esvaziar a fila: isso garante o encapsulamento dos `deque`.

## `tests/cenarios/test_starvation.py` — Testes e documentação

1. **O que T1 prova?**
   Que a prioridade estrita causa starvation: em 16 h o Azul não é atendido e a fila termina com 33 pacientes.
2. **O que T2 prova?**
   Que o aging resolve: promoções às 12:00, 16:00 e 20:00, e atendimento às 20:00 após 720 min, com nível 2.
3. **Se T1 desse 32 ou 34, o que fazer?**
   Conferir a ordem dos passos dentro do minuto (promoção → chegada → atendimento) antes de mudar o teste.

## `tests/unit/test_plantao.py` — Testes e documentação

1. **Como se testa algo sorteado?**
   Com semente fixa: duas simulações com a mesma semente geram as mesmas chegadas e as mesmas durações, o total de chegadas fica perto da taxa configurada (±20%) e toda duração fica entre 5 e 15 min, sem ser sempre igual.
2. **Como se garante que o médico respeita a duração da consulta?**
   Para cada médico, o próximo atendimento nunca começa antes do `fim` do anterior (início + duração sorteada). Outro teste fixa a duração (mínimo = máximo = 10) e confere os inícios exatos: 08:01, 08:11 e 08:21.
3. **Como se testa o evento de promoção?**
   O único médico fica ocupado 5 h com um Laranja; o Azul espera e, aos 240 min, aparece exatamente um evento `PROMOCAO`.

## `tests/cenarios/test_plantao_starvation.py` — Testes e documentação

1. **O que T3 prova?**
   Sem aging, num plantão de 24 h superlotado, chegam mais de 40 Azuis e no máximo um quarto deles é atendido; pelo menos 30 terminam na fila, o mais antigo espera mais de 18 h e, a partir das 14:00, sempre há um Azul com o prazo de 4 h estourado.
2. **O que T4 prova?**
   Com aging, pelo menos metade dos Azuis é atendida, a maior espera fica abaixo de 12 h (e menos da metade da espera sem aging), e o Vermelho não é prejudicado.
3. **Que testes mostram os limites do aging?**
   `test_aging_nao_cria_capacidade` (mesmo número de consultas nas duas políticas), `test_mesmas_duracoes_nas_duas_simulacoes` (mesma agenda de médicos e durações) e `test_sem_sobrecarga_nao_ha_starvation` (com 9 chegadas/h para 12 de capacidade, o problema não aparece).

## `sql/schema.sql` — Banco de dados ⭐

1. **Quais tabelas existem e por quê?**
   - `classificacao`: o catálogo das 5 cores com o SLA.
   - `plantao`: cada execução, com a regra da fila e os parâmetros.
   - `paciente`: quem entrou na fila.
   - `evento_fila`: a trilha de auditoria.
   - `atendimento`: no máximo um por paciente.
2. **Como o banco garante que o histórico não é adulterado?**
   *Triggers* `BEFORE UPDATE` e `BEFORE DELETE` em `evento_fila` e `atendimento` fazem `RAISE(ABORT)`. Correções viram eventos novos, nunca edições.
3. **Por que a chave do paciente é `(plantao_id, id)`?**
   Cada plantão numera os pacientes a partir de 1. Como não se apaga nada, reiniciar a simulação cria um plantão novo, e a chave composta evita conflito entre eles.

## `src/triagem/persistencia/conexao.py` — Banco de dados

1. **O que acontece ao abrir o banco?**
   Cria a pasta e o arquivo se preciso, liga `foreign_keys`, ativa WAL e roda o `schema.sql` (tudo é `IF NOT EXISTS`, então pode rodar sempre). Depois preenche o catálogo de cores com `INSERT OR IGNORE`.
2. **Por que o catálogo vem de `config.py` e não do `schema.sql`?**
   O `schema.sql` é só estrutura (DDL). Os SLAs são configuráveis, e a fonte da verdade é o `config.py`.
3. **Por que `:memory:` nos testes?**
   É um banco temporário na RAM: rápido, isolado entre testes e sem deixar arquivo.

## `src/triagem/persistencia/repositorio.py` — Banco de dados

1. **Como cada gravação vira uma transação?**
   `with self._conexao:` faz `COMMIT` se o bloco termina bem e `ROLLBACK` se der erro. A entrada grava paciente + evento juntos; o atendimento grava atendimento + evento juntos.
2. **Por que os comandos usam `?` em vez de montar o texto do SQL?**
   Parâmetros evitam *SQL injection* e problemas com aspas (ex.: nome "D'Ávila").
3. **De onde a tela tira o histórico?**
   Das consultas `eventos`, `atendimentos`, `listar_plantoes` e `buscar_pacientes`, que fazem `JOIN` com `paciente` e `classificacao` para mostrar nome e cor.

## `src/triagem/persistencia/exportador_sql.py` — Banco de dados

1. **O que é o `logs.sql`?**
   Um script de `INSERT`s que recria o histórico num banco vazio criado pelo `schema.sql`: catálogo, plantões, pacientes, eventos e atendimentos, nessa ordem e dentro de uma transação.
2. **Por que essa ordem?**
   Por causa das chaves estrangeiras: um evento só pode existir se o paciente já existe, e o paciente, se o plantão e a cor já existem.
3. **Como se prova que funciona?**
   O teste `test_logs_recriam_o_historico_em_banco_vazio` executa o schema e o logs num banco novo e compara as contagens de todas as tabelas.

## `tests/integration/test_persistencia.py` — Testes e documentação

1. **Qual teste liga o código às regras de negócio?**
   `test_trilha_de_auditoria_do_azul`: reproduz a tabela da seção 10 (ENTRADA 08:00, PROMOCAO 12:00, ATRASO_SLA 12:00, PROMOCAO 16:00 e 20:00, ATENDIMENTO 20:00), lendo do banco.
2. **Como se testa "nenhuma mudança na memória antes do commit"?**
   Com um `RegistroQueFalha`, que sempre levanta erro: depois da falha, a fila continua com o mesmo tamanho e nenhum evento ou atendimento é registrado.
3. **Como se testa o append-only?**
   Tenta `UPDATE` e `DELETE` em `evento_fila` e `atendimento` e espera o erro "append-only" vindo do *trigger*.

## `app/main.py` — Interface Streamlit

1. **Onde está a regra de ordenação na tela?**
   Em lugar nenhum: a tela chama `SimuladorPlantao.avancar`, `fila.listar_ordenada` e `fila.nivel_efetivo`. Toda regra fica no domínio; a tela só formata (ex.: "⚠️ Atrasado há 3h46"). Os últimos acontecimentos, os atendidos e a auditoria são **lidos do banco**, pelas consultas do repositório; a tela não escreve SQL.
2. **Como a tela mostra o problema da starvation?**
   Avançando o relógio sem aging, a tabela mostra os Azuis no fim da fila com "⚠️ Atrasado" e mais de 200% do prazo usado, enquanto quem chegou depois passa na frente. O gráfico mostra a espera do Azul mais antigo subindo em linha reta. Com aging, aparecem "⬆️ 4 (era 5)", o destaque amarelo e a linha que para de subir.
3. **Que cuidados de acessibilidade foram tomados?**
   A cor nunca aparece sozinha (🔵 Azul, "⚠️ Atrasado" em texto); o destaque tem contraste de 9,9:1; as linhas do gráfico têm pelo menos 3:1 nos temas claro e escuro; o gráfico tem uma tabela equivalente; e a página é declarada em `pt-BR` para o leitor de tela pronunciar certo.

**Pergunta extra provável:** *por que o estado fica em `st.session_state`?* O Streamlit reexecuta o script a cada clique; o `session_state` guarda o simulador (relógio, fila e histórico) entre as execuções. Mudar a política ou os parâmetros reinicia o plantão.
