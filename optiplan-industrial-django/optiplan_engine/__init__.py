"""OptiPlan Industrial Intelligence Engine.

Pacote independente do Django: recebe dados serializáveis (EngineRequest) e devolve resultados
serializáveis (EngineResponse). Não importa nada de django nem de planning.
"""
ENGINE_VERSION = "0.1.0"
SCHEMA_VERSION = "1.0"
REFERENCE_LABEL = ("Referência: modelo do V10 RECONSTRUÍDO a partir dos valores salvos no arquivo; "
                   "NÃO é um resultado resolvido pelo Excel/OpenSolver nem um resultado oficial da equipe.")
