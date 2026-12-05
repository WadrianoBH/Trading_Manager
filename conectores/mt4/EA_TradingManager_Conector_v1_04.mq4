
//+------------------------------------------------------------------+
//|          EA_TradingManager_Conector_v1_04.mq4                    |
//|          Conector MT4 - Trading Manager                          |
//|          Versao 1.04                                              |
//+------------------------------------------------------------------+
#property strict
#property version   "1.04"
#property description "Conector MT4 para o Trading Manager"
#property description "Somente leitura - nao executa operacoes"

//====================================================================
// BLOCO 1 - CONFIGURACOES
//====================================================================

input bool   EA_Ligado = false;

input string URL_API = "http://localhost";

input string UUID_Terminal = "";
input string UUID_Conta = "";
input string Token_Bearer = "";

input int    IntervaloSegundos = 3;
input int    IntervaloHeartbeatSegundos = 10;
input int    TimeoutMs = 5000;

input string ArquivoFila = "TradingManager_snapshot_pendente.json";
input string ArquivoLog = "TradingManager_Conector.log";

//====================================================================
// BLOCO 2 - VARIAVEIS GLOBAIS
//====================================================================

string ENDPOINT_SNAPSHOT = "/api/v1/snapshots/conta";
string ENDPOINT_HEARTBEAT = "/api/v1/terminais/";
string ENDPOINT_TESTE = "/openapi.json";

bool CONECTOR_INICIADO = false;

uint ULTIMO_HEARTBEAT_MS = 0;
bool HEARTBEAT_JA_TENTADO = false;

//====================================================================
// BLOCO 3 - SISTEMA DE LOG
//====================================================================

string DataHoraLog()
{
   datetime agora = TimeLocal();

   MqlDateTime data;
   TimeToStruct(agora, data);

   return StringFormat(
      "%04d-%02d-%02d %02d:%02d:%02d",
      data.year,
      data.mon,
      data.day,
      data.hour,
      data.min,
      data.sec
   );
}

//--------------------------------------------------------------------

void Logar(string mensagem)
{
   string linha = "[" + DataHoraLog() + "] " + mensagem;

   Print(linha);

   ResetLastError();

   int arquivo = FileOpen(
      ArquivoLog,
      FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_SHARE_READ
   );

   if(arquivo == INVALID_HANDLE)
   {
      int erro = GetLastError();

      Print(
         "ERRO AO ABRIR ARQUIVO DE LOG. Codigo: ",
         erro
      );

      return;
   }

   FileSeek(arquivo, 0, SEEK_END);

   uint bytes = FileWriteString(
      arquivo,
      linha + "\r\n"
   );

   FileFlush(arquivo);
   FileClose(arquivo);

   if(bytes == 0)
   {
      Print("ERRO: Nao foi possivel gravar no arquivo de log.");
   }
}

//====================================================================
// BLOCO 4 - GERACAO DE IDENTIFICADOR UNICO
//====================================================================

string GerarUUID()
{
   string caracteres = "0123456789abcdef";
   string uuid = "";

   for(int i = 0; i < 32; i++)
   {
      int numero = MathRand() % 16;
      uuid += StringSubstr(caracteres, numero, 1);
   }

   uuid = StringSubstr(uuid, 0, 12)
          + "4"
          + StringSubstr(uuid, 13);

   int variante = 8 + (MathRand() % 4);

   uuid = StringSubstr(uuid, 0, 16)
          + StringSubstr("89ab", variante - 8, 1)
          + StringSubstr(uuid, 17);

   return(
      StringSubstr(uuid, 0, 8)  + "-" +
      StringSubstr(uuid, 8, 4)  + "-" +
      StringSubstr(uuid, 12, 4) + "-" +
      StringSubstr(uuid, 16, 4) + "-" +
      StringSubstr(uuid, 20, 12)
   );
}

//====================================================================
// BLOCO 5 - DATA E HORA UTC
//====================================================================

string DataHoraUTC()
{
   datetime agora = TimeGMT();

   MqlDateTime data;
   TimeToStruct(agora, data);

   return(
      StringFormat(
         "%04d-%02d-%02dT%02d:%02d:%02dZ",
         data.year,
         data.mon,
         data.day,
         data.hour,
         data.min,
         data.sec
      )
   );
}

//====================================================================
// BLOCO 6 - MONTAGEM DO SNAPSHOT
//====================================================================

string MontarSnapshot()
{
   string identificador = GerarUUID();

   double saldo = AccountBalance();
   double patrimonio = AccountEquity();
   double margem = AccountMargin();
   double margemLivre = AccountFreeMargin();
   double lucroFlutuante = AccountProfit();

   double nivelMargem = 0.0;

   if(margem > 0.0)
      nivelMargem = (patrimonio / margem) * 100.0;

   string moeda = AccountCurrency();

   string json = "";

   json += "{";
   json += "\"versao_protocolo\":1,";
   json += "\"identificador_evento\":\"" + identificador + "\",";
   json += "\"criado_em_utc\":\"" + DataHoraUTC() + "\",";
   json += "\"identificador_terminal\":\"" + UUID_Terminal + "\",";
   json += "\"identificador_conta\":\"" + UUID_Conta + "\",";
   json += "\"plataforma\":\"MT4\",";
   json += "\"dados\":{";
   json += "\"moeda\":\"" + moeda + "\",";
   json += "\"saldo\":\"" + DoubleToString(saldo, 2) + "\",";
   json += "\"patrimonio\":\"" + DoubleToString(patrimonio, 2) + "\",";
   json += "\"margem\":\"" + DoubleToString(margem, 2) + "\",";
   json += "\"margem_livre\":\"" + DoubleToString(margemLivre, 2) + "\",";
   json += "\"nivel_margem\":\"" + DoubleToString(nivelMargem, 2) + "\",";
   json += "\"lucro_flutuante\":\"" + DoubleToString(lucroFlutuante, 2) + "\"";
   json += "},";
   json += "\"dados_originais\":{}";
   json += "}";

   return json;
}

//====================================================================
// BLOCO 7 - FILA LOCAL
//====================================================================

bool SalvarFila(string conteudo)
{
   ResetLastError();

   int arquivo = FileOpen(
      ArquivoFila,
      FILE_WRITE | FILE_TXT | FILE_ANSI
   );

   if(arquivo == INVALID_HANDLE)
   {
      int erro = GetLastError();

      Logar(
         "ERRO AO SALVAR FILA LOCAL. Codigo MQL4: " +
         IntegerToString(erro)
      );

      return false;
   }

   uint bytes = FileWriteString(arquivo, conteudo);

   FileFlush(arquivo);
   FileClose(arquivo);

   if(bytes == 0)
   {
      Logar("ERRO: Nenhum dado foi gravado na fila.");
      return false;
   }

   Logar(
      "Fila local salva. Bytes gravados: " +
      IntegerToString((int)bytes)
   );

   return true;
}

//--------------------------------------------------------------------

string LerFila()
{
   if(!FileIsExist(ArquivoFila))
      return "";

   ResetLastError();

   int arquivo = FileOpen(
      ArquivoFila,
      FILE_READ | FILE_TXT | FILE_ANSI
   );

   if(arquivo == INVALID_HANDLE)
   {
      int erro = GetLastError();

      Logar(
         "ERRO AO LER FILA LOCAL. Codigo MQL4: " +
         IntegerToString(erro)
      );

      return "";
   }

   string conteudo = FileReadString(arquivo);

   FileClose(arquivo);

   return conteudo;
}

//--------------------------------------------------------------------

void LimparFila()
{
   if(!FileIsExist(ArquivoFila))
      return;

   ResetLastError();

   if(!FileDelete(ArquivoFila))
   {
      int erro = GetLastError();

      Logar(
         "AVISO: Nao foi possivel excluir a fila. Codigo: " +
         IntegerToString(erro)
      );

      return;
   }

   Logar("Fila local removida apos confirmacao.");
}

//====================================================================
// BLOCO 8 - MONTAGEM DOS ENDERECOS
//====================================================================

string MontarURL(string endpoint)
{
   string url = URL_API;

   while(StringLen(url) > 0 &&
         StringSubstr(url, StringLen(url) - 1, 1) == "/")
   {
      url = StringSubstr(url, 0, StringLen(url) - 1);
   }

   return url + endpoint;
}

//====================================================================
// BLOCO 9 - IDENTIFICACAO DO CONTEXTO MQL4
//====================================================================

void DiagnosticarContexto()
{
   int tipo = (int)MQLInfoInteger(MQL_PROGRAM_TYPE);
   int testador = (int)MQLInfoInteger(MQL_TESTER);

   Logar("============================================");
   Logar("DIAGNOSTICO DO PROGRAMA MQL4");
   Logar("Nome: " + MQLInfoString(MQL_PROGRAM_NAME));
   Logar("Caminho: " + MQLInfoString(MQL_PROGRAM_PATH));
   Logar("Tipo numerico: " + IntegerToString(tipo));
   Logar("Testador de estrategias: " + IntegerToString(testador));

   if(tipo == PROGRAM_EXPERT)
      Logar("CONTEXTO CONFIRMADO: EXPERT ADVISOR.");
   else if(tipo == PROGRAM_INDICATOR)
      Logar("ATENCAO: CONTEXTO IDENTIFICADO COMO INDICADOR.");
   else if(tipo == PROGRAM_SCRIPT)
      Logar("CONTEXTO IDENTIFICADO COMO SCRIPT.");
   else
      Logar("CONTEXTO MQL4 DIFERENTE DO ESPERADO.");

   Logar("============================================");
}

//====================================================================
// BLOCO 10 - ENVIO DO HEARTBEAT
//====================================================================

void ProcessarHeartbeat()
{
   // Controla o intervalo independentemente do snapshot.
   // GetTickCount evita depender do relogio do Windows.

   uint agora = GetTickCount();

   uint intervaloMs =
      (uint)IntervaloHeartbeatSegundos * 1000;

   if(HEARTBEAT_JA_TENTADO)
   {
      uint tempoDecorrido =
         (uint)(agora - ULTIMO_HEARTBEAT_MS);

      if(tempoDecorrido < intervaloMs)
         return;
   }

   // Registra a tentativa antes da requisicao.
   // Se houver falha, a proxima tentativa ocorrera no intervalo seguinte.

   ULTIMO_HEARTBEAT_MS = agora;
   HEARTBEAT_JA_TENTADO = true;

   string endpoint =
      ENDPOINT_HEARTBEAT +
      UUID_Terminal +
      "/heartbeat";

   string url = MontarURL(endpoint);

   Logar("--------------------------------------------");
   Logar("ENVIANDO HEARTBEAT");
   Logar("URL: " + url);
   Logar("Intervalo: " +
         IntegerToString(IntervaloHeartbeatSegundos) +
         " segundos.");

   // O token e utilizado somente no cabecalho.
   // Nunca registrar o token no arquivo de log.

   string cabecalhos =
      "Authorization: Bearer " + Token_Bearer + "\r\n" +
      "Accept: application/json\r\n";

   char dadosEnvio[];
   char resposta[];

   string cabecalhosResposta = "";

   // O endpoint de heartbeat nao exige corpo JSON.
   ArrayResize(dadosEnvio, 0);

   ResetLastError();

   int codigoHTTP = WebRequest(
      "POST",
      url,
      cabecalhos,
      TimeoutMs,
      dadosEnvio,
      resposta,
      cabecalhosResposta
   );

   if(codigoHTTP == -1)
   {
      int erro = GetLastError();

      Logar("FALHA NO ENVIO DO HEARTBEAT.");
      Logar("Codigo MQL4: " + IntegerToString(erro));

      if(erro == 4060)
         Logar("ERRO 4060: WebRequest nao permitido neste contexto.");
      else if(erro == 5200)
         Logar("ERRO 5200: endereco invalido.");
      else if(erro == 5201)
         Logar("ERRO 5201: falha de conexao.");
      else if(erro == 5202)
         Logar("ERRO 5202: tempo limite excedido.");
      else if(erro == 5203)
         Logar("ERRO 5203: erro na requisicao HTTP.");

      Logar("O envio dos snapshots continuara normalmente.");

      return;
   }

   string corpoResposta = CharArrayToString(
      resposta,
      0,
      -1,
      CP_UTF8
   );

   Logar("RESPOSTA HEARTBEAT HTTP: " +
         IntegerToString(codigoHTTP));

   if(codigoHTTP == 200)
   {
      if(StringFind(corpoResposta, "\"status\":\"online\"") >= 0 ||
         StringFind(corpoResposta, "\"status\": \"online\"") >= 0)
      {
         Logar("HEARTBEAT CONFIRMADO PELO TRADING MANAGER.");
         return;
      }
   }

   Logar("HEARTBEAT NAO CONFIRMADO PELO SERVIDOR.");
   Logar("Resposta: " + corpoResposta);
}

//====================================================================
// BLOCO 11 - TESTE INDEPENDENTE DA API
//====================================================================

bool TestarComunicacao()
{
   string url = MontarURL(ENDPOINT_TESTE);

   Logar("--------------------------------------------");
   Logar("TESTE INICIAL DE COMUNICACAO");
   Logar("Endereco: " + url);
   Logar("Metodo: GET");
   Logar("Autenticacao: nao necessaria para este teste.");

   char dados[];
   char resposta[];

   string cabecalhosResposta = "";

   ArrayResize(dados, 0);

   ResetLastError();

   int codigoHTTP = WebRequest(
      "GET",
      url,
      "",
      TimeoutMs,
      dados,
      resposta,
      cabecalhosResposta
   );

   if(codigoHTTP == -1)
   {
      int erro = GetLastError();

      Logar("TESTE INICIAL FALHOU.");
      Logar("Codigo MQL4: " + IntegerToString(erro));

      if(erro == 4060)
      {
         Logar("ERRO 4060: WebRequest nao permitido neste contexto.");
         Logar("Confira o tipo de programa registrado no diagnostico.");
      }
      else if(erro == 5200)
      {
         Logar("ERRO 5200: endereco invalido.");
      }
      else if(erro == 5201)
      {
         Logar("ERRO 5201: nao foi possivel conectar.");
      }
      else if(erro == 5202)
      {
         Logar("ERRO 5202: tempo limite excedido.");
      }
      else
      {
         Logar("Falha diferente das classificadas.");
      }

      return false;
   }

   string corpo = CharArrayToString(
      resposta,
      0,
      -1,
      CP_UTF8
   );

   Logar("TESTE INICIAL CONCLUIDO.");
   Logar("Resposta HTTP: " + IntegerToString(codigoHTTP));
   Logar("Tamanho da resposta: " + IntegerToString(StringLen(corpo)));

   if(codigoHTTP >= 200 && codigoHTTP < 300)
   {
      Logar("COMUNICACAO HTTP CONFIRMADA.");
      return true;
   }

   Logar("Servidor respondeu com status HTTP diferente de sucesso.");

   return false;
}

//====================================================================
// BLOCO 12 - ENVIO DO SNAPSHOT
//====================================================================

bool EnviarSnapshot(string json)
{
   string url = MontarURL(ENDPOINT_SNAPSHOT);

   Logar("--------------------------------------------");
   Logar("INICIANDO ENVIO DO SNAPSHOT");
   Logar("URL: " + url);
   Logar("Tamanho do JSON: " + IntegerToString(StringLen(json)));

   string cabecalhos =
      "Authorization: Bearer " + Token_Bearer + "\r\n" +
      "Content-Type: application/json\r\n" +
      "Accept: application/json\r\n";

   char dadosEnvio[];
   char resposta[];

   string cabecalhosResposta = "";

   ResetLastError();

   int tamanho = StringToCharArray(
      json,
      dadosEnvio,
      0,
      WHOLE_ARRAY,
      CP_UTF8
   );

   if(tamanho <= 1)
   {
      Logar("ERRO: Nao foi possivel preparar o JSON.");
      return false;
   }

   ArrayResize(dadosEnvio, tamanho - 1);

   Logar("JSON preparado para transmissao.");
   Logar("Bytes preparados: " + IntegerToString(tamanho - 1));
   Logar("Executando requisicao POST...");

   ResetLastError();

   int codigoHTTP = WebRequest(
      "POST",
      url,
      cabecalhos,
      TimeoutMs,
      dadosEnvio,
      resposta,
      cabecalhosResposta
   );

   if(codigoHTTP == -1)
   {
      int erro = GetLastError();

      Logar("FALHA NA COMUNICACAO COM A API.");
      Logar("Codigo MQL4: " + IntegerToString(erro));
      Logar("Snapshot mantido na fila.");

      if(erro == 4060)
         Logar("ERRO 4060: funcao nao autorizada neste contexto.");
      else if(erro == 5200)
         Logar("ERRO 5200: endereco invalido.");
      else if(erro == 5201)
         Logar("ERRO 5201: falha de conexao.");
      else if(erro == 5202)
         Logar("ERRO 5202: tempo limite excedido.");
      else if(erro == 5203)
         Logar("ERRO 5203: erro na requisicao HTTP.");

      return false;
   }

   string corpoResposta = CharArrayToString(
      resposta,
      0,
      -1,
      CP_UTF8
   );

   Logar("CODIGO HTTP: " + IntegerToString(codigoHTTP));
   Logar("TAMANHO DA RESPOSTA: " + IntegerToString(StringLen(corpoResposta)));
   Logar("RESPOSTA DA API: " + corpoResposta);

   if(codigoHTTP == 200)
   {
      if(StringFind(corpoResposta, "\"status\":\"recebido\"") >= 0 ||
         StringFind(corpoResposta, "\"status\": \"recebido\"") >= 0 ||
         StringFind(corpoResposta, "\"status\":\"duplicado\"") >= 0 ||
         StringFind(corpoResposta, "\"status\": \"duplicado\"") >= 0)
      {
         Logar("SNAPSHOT CONFIRMADO PELO TRADING MANAGER.");
         return true;
      }
   }

   Logar("SERVIDOR NAO CONFIRMOU O SNAPSHOT.");
   Logar("Fila mantida para nova tentativa.");

   return false;
}

//====================================================================
// BLOCO 13 - ROTINA DE TRANSMISSAO
//====================================================================

void ProcessarSnapshot()
{
   if(!EA_Ligado)
      return;

   string json = LerFila();

   if(json == "")
   {
      Logar("Preparando novo snapshot...");

      json = MontarSnapshot();

      if(!SalvarFila(json))
         return;

      Logar("Novo evento salvo na fila local.");
   }
   else
   {
      Logar("Snapshot pendente encontrado.");
      Logar("Reenviando o mesmo evento.");
   }

   if(EnviarSnapshot(json))
   {
      LimparFila();

      Logar("TRANSMISSAO CONCLUIDA.");
      Logar("Aguardando proximo intervalo.");
   }
}

//====================================================================
// BLOCO 14 - INICIALIZACAO
//====================================================================

int OnInit()
{
   MathSrand((int)(TimeLocal() + GetTickCount()));

   Logar("============================================");
   Logar("TRADING MANAGER - CONECTOR MT4");
   Logar("VERSAO 1.04");
   Logar("============================================");

   Logar("Arquivo de log: " + ArquivoLog);
   Logar("Pasta: MQL4\\Files");

   DiagnosticarContexto();

   if(!EA_Ligado)
   {
      Logar("CONECTOR DESLIGADO.");
      Logar("Altere EA_Ligado para true nas configuracoes.");
      return INIT_SUCCEEDED;
   }

   if(UUID_Terminal == "" ||
      UUID_Conta == "" ||
      Token_Bearer == "")
   {
      Logar("ERRO: UUIDs ou token nao configurados.");
      return INIT_PARAMETERS_INCORRECT;
   }

   if(IntervaloSegundos < 1 ||
      IntervaloHeartbeatSegundos < 1 ||
      TimeoutMs < 1000)
   {
      Logar("ERRO: Verifique intervalo, heartbeat e timeout.");
      return INIT_PARAMETERS_INCORRECT;
   }

   Logar("Conta MT4: " + IntegerToString(AccountNumber()));
   Logar("Moeda: " + AccountCurrency());
   Logar("Servidor configurado: " + URL_API);

   bool comunicacao = TestarComunicacao();

   if(comunicacao)
      Logar("TESTE INICIAL: COMUNICACAO DISPONIVEL.");
   else
      Logar("TESTE INICIAL: COMUNICACAO NAO CONFIRMADA.");

   if(!EventSetTimer(IntervaloSegundos))
   {
      int erro = GetLastError();

      Logar(
         "ERRO AO INICIAR TEMPORIZADOR: " +
         IntegerToString(erro)
      );

      return INIT_FAILED;
   }

   CONECTOR_INICIADO = true;

   HEARTBEAT_JA_TENTADO = false;
   ULTIMO_HEARTBEAT_MS = 0;

   Logar("CONECTOR INICIADO.");
   Logar("Intervalo dos snapshots: " +
         IntegerToString(IntervaloSegundos) + " segundos.");
   Logar("Intervalo do heartbeat: " +
         IntegerToString(IntervaloHeartbeatSegundos) + " segundos.");
   Logar("Registro de logs ativo.");

   return INIT_SUCCEEDED;
}

//====================================================================
// BLOCO 15 - TEMPORIZADOR
//====================================================================

void OnTimer()
{
   if(!CONECTOR_INICIADO || !EA_Ligado)
      return;

   // Heartbeat independente do envio financeiro.
   ProcessarHeartbeat();

   // Preserva o processamento original dos snapshots.
   ProcessarSnapshot();
}

//====================================================================
// BLOCO 16 - FINALIZACAO
//====================================================================

void OnDeinit(const int motivo)
{
   EventKillTimer();

   CONECTOR_INICIADO = false;

   Logar("CONECTOR TRADING MANAGER FINALIZADO.");
   Logar("Motivo: " + IntegerToString(motivo));
}

//====================================================================
// BLOCO 17 - EVENTO DE TICK
//====================================================================

void OnTick()
{
   // Intencionalmente vazio.
   // A transmissao e controlada pelo temporizador.
}

//+------------------------------------------------------------------+
//| FIM DO EA                                                        |
//+------------------------------------------------------------------+
