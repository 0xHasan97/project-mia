import { __esmMin } from "./rolldown-runtime-DXoylpqc.js";
import { ArtifactReaderFailure, init_ArtifactReader } from "./ArtifactReader-DUY5Zko6.js";
import { analysisErrorWithCleanupFailure, init_analysisErrorCleanup } from "./analysisErrorCleanup-TCVO1Mqx.js";
import { bindArtifactFileCleanup, init_ArtifactFileOperation } from "./ArtifactFileOperation-BfFl6jWx.js";
import { ProviderCleanupError, init_providerCleanupError } from "./providerCleanupError-CL66-eIS.js";
import { completedStableArtifactObservation, init_StableArtifactObservation } from "./StableArtifactObservation-CPMbmcnk.js";

//#region dist/artifacts/StableArtifactFailure.js
var artifactCleanupFailure, projectArtifactCloseFailure, projectStableArtifactFailure;
function init_StableArtifactFailure() {
	return (init_StableArtifactFailure = __esmMin((() => {
		init_analysisErrorCleanup();
		init_providerCleanupError();
		init_ArtifactReader();
		init_ArtifactFileOperation();
		init_StableArtifactObservation();
		artifactCleanupFailure = (cause, providerId, operation) => {
			if (!(cause instanceof ArtifactReaderFailure) || cause.cleanup === undefined) return undefined;
			return new ProviderCleanupError(providerId, cause.cleanup.resources, { reason: cause.cleanup.reason }, {
				cause,
				operation
			});
		};
		projectArtifactCloseFailure = (cause, providerId, operation) => {
			const error = artifactCleanupFailure(cause, providerId, operation);
			if (error === undefined) return cause;
			bindArtifactFileCleanup(cause, error);
			return error;
		};
		projectStableArtifactFailure = (cause, primary, path, providerId, operation) => {
			const observation = completedStableArtifactObservation(cause, path);
			if (observation !== undefined) primary.retainPartialObservation(observation);
			const cleanup = artifactCleanupFailure(cause, providerId, operation);
			if (cleanup === undefined) return primary;
			const error = analysisErrorWithCleanupFailure(primary, cleanup, operation);
			bindArtifactFileCleanup(cause, error);
			return error;
		};
	})))();
}

//#endregion
export { init_StableArtifactFailure, projectArtifactCloseFailure, projectStableArtifactFailure };