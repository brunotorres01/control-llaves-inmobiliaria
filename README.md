# Controle de chaves de imóveis

Sistema web para registrar empréstimos e devoluções de chaves em uma imobiliária, substituindo o controle em planilhas Excel. Desenvolvido para uso interno em uma rede com cerca de cinco computadores, com uma interface simples em espanhol.

Versão atual: **0.3 — em desenvolvimento e validação**.

## Funcionalidades

- Quadro de chaves com número da posição, endereço, disponibilidade e busca enquanto se digita.
- Cadastro, edição e retirada de chaves, preservando o histórico.
- Controle de quantidades e de jogos independentes da mesma propriedade.
- Empréstimos com identificação da pessoa e registro de quem entregou a chave.
- Devoluções com identificação do funcionário que recebeu.
- Mudança de posição e troca de números no quadro físico.
- Histórico de empréstimos, devoluções e alterações administrativas.
- Acesso por nome e senha, perfis de administrador e funcionário e opção de manter a sessão aberta.
- Validação de documentos e telefones de diferentes países.
- Exportação de histórico em CSV e cópias de segurança.

## Tecnologias

Python, Flask, Waitress e SQLite no servidor. HTML, CSS e JavaScript na interface, com recursos locais e sem dependência de bibliotecas visuais externas.

A aplicação e o banco ficam na máquina central. As demais máquinas acessam pelo navegador; o arquivo do banco não é compartilhado diretamente pela rede.

## Como testar no Windows

1. Instale Python 3.11 ou superior, de 64 bits, com a opção de adicionar ao PATH.
2. Baixe o projeto e extraia os arquivos.
3. Execute `PREPARAR.bat` para instalar as dependências. Esse passo precisa de Internet.
4. Execute `INICIAR_PRUEBA.bat` e acesse `http://127.0.0.1:8080`.
5. Crie o primeiro acesso na própria máquina. O modo de demonstração usa propriedades fictícias.

Depois da preparação, os recursos da aplicação funcionam localmente. O servidor precisa permanecer iniciado durante o uso.

Para instalação, atualização, rede, recuperação de acesso e restauração de backups, consulte o [guia de uso em espanhol](docs/GUIA_USO_ES.md).

## Testes

Com as dependências instaladas:

```sh
python -m unittest discover -s tests -v
node tests/test_validation_js.cjs
```

A versão 0.3 passou em 35 testes Python e 23 casos dos validadores JavaScript no ambiente de desenvolvimento Linux. Consulte [VALIDACION.md](VALIDACION.md) para os cenários verificados e as verificações ainda pendentes.

## Estado do projeto

Esta versão serve para demonstrar e validar o fluxo de trabalho. A migração definitiva da planilha, a avaliação com os funcionários e os testes de desempenho nos computadores da imobiliária ainda precisam ser concluídos. A implantação também prevê HTTPS interno, início automático e armazenamento externo dos backups.

O repositório contém o código, o logo fornecido e a documentação. Planilhas de clientes, bancos de dados, senhas e arquivos gerados em execução não fazem parte da publicação.

## Autor

[Bruno Rafael Rodrigues Torres](https://github.com/brunotorres01)
