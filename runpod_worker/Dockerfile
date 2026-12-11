# Official PyTorch CUDA image; inference is remote and does not run in the local .venv.
FROM pytorch/pytorch:2.7.0-cuda12.8-cudnn9-devel

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STAND_IN_DIR=/opt/Stand-In \
    MODEL_CACHE_DIR=/runpod-volume/checkpoints \
    HF_HOME=/runpod-volume/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg git libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Pin the upstream implementation that includes the documented Wan 2.2 path.
ARG STAND_IN_REF=e351224366be169076e94af1454115d91d458313
RUN git clone https://github.com/WeChatCV/Stand-In.git ${STAND_IN_DIR} \
    && git -C ${STAND_IN_DIR} checkout ${STAND_IN_REF}

RUN python -m pip install --upgrade pip \
    && python -m pip install -r ${STAND_IN_DIR}/requirements.txt \
    && python -m pip install runpod

COPY runpod_worker/handler.py /opt/studio/handler.py
WORKDIR ${STAND_IN_DIR}

CMD ["python", "/opt/studio/handler.py"]
