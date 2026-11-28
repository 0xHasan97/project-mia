/** Preserve direct links using the snapshot's authenticated immutable records. */
export const snapshotReplayBinding = (evidence, records) => {
    if (evidence.evidence_links.length === 0)
        return { evidenceId: evidence.evidence_id };
    const sources = [];
    for (const id of evidence.evidence_links) {
        const source = records.get(id);
        // An external link without its source cannot be represented by sourceEvidence.
        if (source === undefined)
            return null;
        sources.push(source);
    }
    return {
        evidenceId: evidence.evidence_id,
        sourceEvidence: Object.freeze(sources),
    };
};
