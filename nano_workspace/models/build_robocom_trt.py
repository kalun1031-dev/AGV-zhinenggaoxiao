#!/usr/bin/env python3
import os
import time

import tensorrt as trt


BASE = os.path.dirname(os.path.abspath(__file__))
ONNX_PATH = os.environ.get("ONNX_PATH", os.path.join(BASE, "robocom_v2_best.onnx"))
ENGINE_PATH = os.environ.get("ENGINE_PATH", os.path.join(BASE, "robocom_v2_best.engine"))
WORKSPACE = int(os.environ.get("TRT_WORKSPACE", str(1 << 30)))
TRT_LOGGER = trt.Logger(trt.Logger.WARNING)


def set_workspace(config):
    if hasattr(config, "set_memory_pool_limit"):
        config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, WORKSPACE)
    else:
        config.max_workspace_size = WORKSPACE


def main():
    explicit_batch = 1 << int(trt.NetworkDefinitionCreationFlag.EXPLICIT_BATCH)
    builder = trt.Builder(TRT_LOGGER)
    network = builder.create_network(explicit_batch)
    config = builder.create_builder_config()
    set_workspace(config)

    if builder.platform_has_fast_fp16:
        config.set_flag(trt.BuilderFlag.FP16)

    parser = trt.OnnxParser(network, TRT_LOGGER)
    with open(ONNX_PATH, "rb") as f:
        ok = parser.parse(f.read())
    if not ok:
        for i in range(parser.num_errors):
            print(parser.get_error(i))
        raise SystemExit(1)

    print("onnx", ONNX_PATH)
    for i in range(network.num_inputs):
        inp = network.get_input(i)
        print("input", i, inp.name, inp.shape)
        if -1 in tuple(inp.shape):
            profile = builder.create_optimization_profile()
            profile.set_shape(inp.name, (1, 3, 640, 640), (1, 3, 640, 640), (1, 3, 640, 640))
            config.add_optimization_profile(profile)
    for i in range(network.num_outputs):
        out = network.get_output(i)
        print("output", i, out.name, out.shape)

    t0 = time.time()
    if hasattr(builder, "build_serialized_network"):
        serialized = builder.build_serialized_network(network, config)
    else:
        engine = builder.build_engine(network, config)
        serialized = engine.serialize() if engine else None
    if not serialized:
        raise SystemExit("FAILED")

    engine_dir = os.path.dirname(ENGINE_PATH)
    if engine_dir:
        os.makedirs(engine_dir, exist_ok=True)
    with open(ENGINE_PATH, "wb") as f:
        f.write(serialized)
    size_mb = os.path.getsize(ENGINE_PATH) / 1e6
    print("Engine built in {:.0f}s size={:.1f}MB path={}".format(time.time() - t0, size_mb, ENGINE_PATH))


if __name__ == "__main__":
    main()
