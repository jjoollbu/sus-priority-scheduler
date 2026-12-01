"""Plantão com muitos pacientes: o mesmo fluxo com e sem aging, lado a lado.

Uso: python scripts/demo_plantao.py [--horas 24] [--chegadas 15] [--medicos 2]
                                    [--semente 42]

A duração de cada consulta é sorteada pelo simulador (não é um parâmetro).
"""

from __future__ import annotations

import argparse

from triagem.dominio.enums import ClassificacaoRisco, TipoEvento
from triagem.fila.plantao import ConfigPlantao, SimuladorPlantao, rodar_plantao
from triagem.fila.politicas import PoliticaAging, PoliticaSemAging


def horas_e_minutos(minutos: float) -> str:
    """Formata minutos como '9h36'."""
    total = round(minutos)
    return f"{total // 60}h{total % 60:02d}"


def tabela_por_cor(sem: SimuladorPlantao, com: SimuladorPlantao) -> None:
    """Imprime, por cor, atendidos e maior espera nas duas políticas."""
    print(
        f"{'Cor':<9}{'Chegaram':>9} | {'SEM aging: atendidos':>21}{'maior espera':>14}"
        f" | {'COM aging: atendidos':>21}{'maior espera':>14}"
    )
    print("-" * 94)
    for r_sem, r_com in zip(sem.resumo_por_cor(), com.resumo_por_cor(), strict=True):
        print(
            f"{r_sem.cor.cor:<9}{r_sem.chegaram:>9} | "
            f"{r_sem.atendidos:>21}{horas_e_minutos(r_sem.maior_espera):>14} | "
            f"{r_com.atendidos:>21}{horas_e_minutos(r_com.maior_espera):>14}"
        )
    print("(maior espera inclui quem ainda está na fila ao fim do plantão)")


def historia_de_um_azul(sem: SimuladorPlantao, com: SimuladorPlantao) -> None:
    """Conta, nas duas políticas, o que houve com o primeiro Azul esquecido.

    É o primeiro Azul que, sem aging, nunca foi chamado. Se todos foram
    chamados, usa o primeiro Azul que chegou.
    """
    chegadas = [e for e in sem.eventos if e.tipo is TipoEvento.ENTRADA]
    azuis = [e.paciente for e in chegadas if e.paciente.classificacao.nivel == 5]
    if not azuis:
        print("Nenhum paciente Azul chegou neste plantão.")
        return
    azul = next((p for p in azuis if sem.atendimento_de(p.id) is None), azuis[0])
    print(
        f"{azul.nome} (id {azul.id}, Azul — {azul.queixa}) chegou às "
        f"{azul.chegada:%H:%M}."
    )
    for rotulo, sim in (("SEM aging", sem), ("COM aging", com)):
        registro = sim.atendimento_de(azul.id)
        if registro is None:
            espera = azul.tempo_espera(sim.relogio.agora())
            print(
                f"  {rotulo}: NUNCA foi chamado. Fim do plantão e ainda esperando "
                f"há {horas_e_minutos(espera)}."
            )
        else:
            print(
                f"  {rotulo}: atendido às {registro.inicio:%d/%m %H:%M}, após "
                f"{horas_e_minutos(registro.espera_min)} "
                f"(nível efetivo {registro.nivel_efetivo})."
            )


def evolucao_da_espera(sem: SimuladorPlantao, com: SimuladorPlantao) -> None:
    """Maior espera de Azul na fila a cada 2 h, nas duas políticas."""
    print(f"{'Hora':<12}{'SEM aging':>12}{'COM aging':>12}")
    azul = ClassificacaoRisco.AZUL
    for a_sem, a_com in list(zip(sem.amostras, com.amostras, strict=True))[::12]:
        print(
            f"{a_sem.instante:%d/%m %H:%M} "
            f"{horas_e_minutos(a_sem.maior_espera_por_cor[azul]):>11}"
            f"{horas_e_minutos(a_com.maior_espera_por_cor[azul]):>12}"
        )


def main() -> None:
    """Roda o plantão com e sem aging e imprime o relatório."""
    parser = argparse.ArgumentParser(description="Plantão com e sem aging")
    parser.add_argument("--horas", type=int, default=24)
    parser.add_argument("--chegadas", type=float, default=15.0, help="por hora")
    parser.add_argument("--medicos", type=int, default=2)
    parser.add_argument("--semente", type=int, default=42)
    args = parser.parse_args()

    config = ConfigPlantao(
        chegadas_por_hora=args.chegadas,
        medicos=args.medicos,
        semente=args.semente,
    )
    sem = rodar_plantao(PoliticaSemAging(), args.horas, config)
    com = rodar_plantao(PoliticaAging(), args.horas, config)

    print(f"=== Plantão de {args.horas} h ===")
    print(
        f"Demanda: {config.chegadas_por_hora:g} pacientes/h | Capacidade média: "
        f"{config.capacidade_por_hora:g}/h ({config.medicos} médicos, consulta "
        f"sorteada entre {config.consulta_min} e {config.consulta_max} min)"
    )
    print(
        "As duas simulações recebem exatamente os mesmos pacientes e as mesmas "
        "durações de consulta.\n"
    )

    print("--- 1. Resultado por cor ---")
    tabela_por_cor(sem, com)

    print("\n--- 2. A história de um paciente de baixa prioridade ---")
    historia_de_um_azul(sem, com)

    print("\n--- 3. Há quanto tempo o Azul mais antigo está esperando ---")
    evolucao_da_espera(sem, com)

    print(
        f"\nTotal atendido: SEM aging {len(sem.atendimentos)} | "
        f"COM aging {len(com.atendimentos)}  (o aging não cria capacidade: só "
        "reparte a espera para ninguém ficar esquecido)"
    )


if __name__ == "__main__":
    main()
