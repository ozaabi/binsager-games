FROM python:3.12-slim
WORKDIR /app
COPY server.py index.html questions.json undercover.py pairs.json storage.py bara.py words.json quiz.py quiz_bank.py culture_bank.py difficulty.py falcon.py falcon_bank.json league.py projection.py display.html rare.py rare_bank.py solo.py solo_bank.py ./
COPY falcon_assets ./falcon_assets
ENV PORT=8080
EXPOSE 8080
CMD ["python", "server.py"]

