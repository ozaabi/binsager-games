FROM python:3.12-slim
WORKDIR /app
COPY server.py index.html questions.json undercover.py pairs.json storage.py inventory.py bara.py words.json quiz.py quiz_bank.py culture_bank.py difficulty.py falcon.py falcon_bank.json falcon_extra.json falcon_extra.zip falcon_photos.json falcon_photos.zip league.py projection.py display.html rare.py rare_bank.py rare_extra.py rare_content.py rare_content.tsv solo.py solo_bank.py rare-preview.html summit_bank.json summit-theme.css ./
COPY falcon_assets ./falcon_assets
ENV PORT=8080
EXPOSE 8080
CMD ["python", "server.py"]

