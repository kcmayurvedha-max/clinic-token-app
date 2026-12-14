FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV PORT=8080
ENV CLINIC_DATA_DIR=/data
EXPOSE 8080
CMD ["python3", "app.py"]
