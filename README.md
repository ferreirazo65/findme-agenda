# Find Me Agenda 1.0 — base inicial

Teste no Windows: abra o terminal nesta pasta e execute `python -m http.server 8000 --directory public`. Acesse http://localhost:8000. Requer Python 3.9+.

Publicação: crie um repositório GitHub separado, envie todos os arquivos (inclusive .github), conecte ao Cloudflare Pages, escolha sem framework, sem comando de build, diretório de saída `public`. Não habilite serviços pagos. Verifique franquias atuais. No GitHub, habilite Actions e execute Atualizar agenda manualmente para testar. A rotina está configurada para 2 vezes ao dia; agendamentos podem atrasar. O deploy depende da integração Git do Pages.

Fontes: `sources.json` começa vazio. Cadastre apenas feeds HTTPS autorizados no formato `[ {"url":"URL real do feed"} ]`. O feed deve retornar uma lista ou objeto `items` contendo registros com name, category (Sambas, Eventos, Turismo, Gastronomia, Lazer, Carnaval), bairro, address, date (AAAA-MM-DD ou vazio para local fixo), time e source (URL oficial). Fontes com outros formatos precisam de adaptador específico. Nenhuma fonte real foi conectada ou validada. Não há coleta de Instagram nem Google Places. O script mantém dados anteriores em caso de erro, remove eventos passados e deduplica por nome/bairro/data/hora. Não garante confirmação de horários.

Patrocinadores: editar public/sponsors.json com lista de objetos name, url, active (true/false), priority (alta/media/normal), start/end (AAAA-MM-DD opcionais). Rotação local de 8 segundos, com pesos 5/3/1 e sem repetição consecutiva quando possível (essa regra pode alterar proporções). Não há painel administrativo, analytics ou upload de fotos nesta base.

Agenda manual opcional: public/agenda.json, objeto items com o mesmo formato. O site inicia vazio para não divulgar eventos fictícios. O link do aplicativo usa o endereço informado anteriormente, não verificado. Nenhuma conta externa foi criada, nenhum deploy efetuado e o aplicativo atual não foi alterado.
