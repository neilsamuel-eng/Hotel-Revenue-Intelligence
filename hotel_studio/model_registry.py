"""Local, versioned MLflow artifact publication and resolution."""

from dataclasses import dataclass
from pathlib import Path

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from .prediction import CancellationPredictor

MODEL_NAME = "hotel-decision-models"


@dataclass(frozen=True)
class RegisteredModel:
    name: str
    version: str
    run_id: str
    sha256: str


class LocalModelRegistry:
    def __init__(self, root: Path):
        root = root.resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.artifacts = (root / "artifacts").as_uri()
        uri = f"sqlite:///{(root / 'mlflow.db').as_posix()}"
        self.client = MlflowClient(tracking_uri=uri, registry_uri=uri)

    def publish(
        self,
        bundle: Path,
        report: Path,
        digest: str,
        *,
        params: dict[str, int],
        metrics: dict[str, float],
    ) -> RegisteredModel:
        experiment = self.client.get_experiment_by_name(MODEL_NAME)
        experiment_id = (
            experiment.experiment_id
            if experiment
            else self.client.create_experiment(
                MODEL_NAME, artifact_location=self.artifacts
            )
        )
        run = self.client.create_run(experiment_id)
        run_id = run.info.run_id
        try:
            for name, value in params.items():
                self.client.log_param(run_id, name, value)
            for name, value in metrics.items():
                self.client.log_metric(run_id, name, value)
            self.client.log_artifact(run_id, str(bundle))
            self.client.log_artifact(run_id, str(report))
            try:
                self.client.create_registered_model(MODEL_NAME)
            except MlflowException as error:
                if error.error_code != "RESOURCE_ALREADY_EXISTS":
                    raise
            version = self.client.create_model_version(
                MODEL_NAME,
                f"{run.info.artifact_uri}/{bundle.name}",
                run_id,
                tags={"sha256": digest, "artifact": bundle.name},
            )
        except Exception:
            self.client.set_terminated(run_id, "FAILED")
            raise
        self.client.set_terminated(run_id, "FINISHED")
        return RegisteredModel(MODEL_NAME, str(version.version), run_id, digest)

    def load(self, name: str, version: str) -> CancellationPredictor:
        model = self.client.get_model_version(name, version)
        if model.status != "READY" or not model.run_id:
            raise ValueError("Model version is not ready to serve")
        artifact = model.tags["artifact"]
        if Path(artifact).name != artifact:
            raise ValueError("Expected a registered artifact filename")
        path = self.client.download_artifacts(model.run_id, artifact)
        return CancellationPredictor.from_trusted_file(Path(path), model.tags["sha256"])
