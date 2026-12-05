
from sqlalchemy import text
from app.database import obter_mecanismo_banco

mecanismo = obter_mecanismo_banco()

consulta = text("""
    SELECT
        s.id,
        s.coletado_em,
        s.recebido_em,
        s.moeda,
        s.saldo,
        s.patrimonio,
        s.margem,
        s.margem_livre,
        s.nivel_margem,
        s.lucro_flutuante,
        c.numero_conta,
        t.nome_dispositivo
    FROM forex.snapshots_contas s
    JOIN forex.contas c
        ON c.id = s.conta_id
    LEFT JOIN forex.terminais t
        ON t.id = s.terminal_id
    WHERE s.conta_id = 1
      AND s.terminal_id = 2
    ORDER BY s.recebido_em DESC
    LIMIT 10
""")

with mecanismo.connect() as conexao:
    resultados = conexao.execute(consulta).mappings().all()

print("\n=== SNAPSHOTS RECEBIDOS PELO TRADING MANAGER ===")

if not resultados:
    print("Nenhum snapshot encontrado.")
else:
    for registro in resultados:
        print("\n----------------------------------------")
        for campo, valor in registro.items():
            print(f"{campo}: {valor}")

    print("\nTotal de registros exibidos:", len(resultados))
python -m uvicorn main:app --host 127.0.0.1 --port 80