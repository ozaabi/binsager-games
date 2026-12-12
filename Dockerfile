FROM python:3.12-slim
WORKDIR /app
COPY server.py index.html questions.json undercover.py pairs.json storage.py bara.py words.json ./
ENV PORT=8080
EXPOSE 8080
CMD ["python", "server.py"]
