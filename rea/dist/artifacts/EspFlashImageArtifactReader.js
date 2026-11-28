import { Readable, Transform, pipeline } from "node:stream";
import { ESP_CHIP_TABLE_SOURCE } from "../domain/firmware/espChips.js";
import { espErasedSlotLimitation, espFlashPartitionFacts, finishEspFlashLayout, planEspFlashLayout, } from "../domain/firmware/espFlashLayout.js";
import { locateEspFlashLayout, } from "../domain/firmware/espFlashLocation.js";
import { offsetText } from "../domain/firmware/espImageStructures.js";
import { ESP_OTA_SELECT_ENTRY_BYTES } from "../domain/firmware/espOtaData.js";
import { isEspAppPartition } from "../domain/firmware/espPartitionTable.js";
import { ArtifactReaderFailure, copyArtifactEntry, sameArtifactEntry, } from "./ArtifactReader.js";
import { ArtifactResourceScope } from "./ArtifactResourceScope.js";
import { assertArtifactReadActive } from "./ArtifactFileOperation.js";
import { ArtifactFileSource } from "./ArtifactFileSource.js";
import { decodeEspFlashImage, firstUnerasedInRange, readEspFlashRange, writtenExtents, } from "./EspFlashRegionReads.js";
import { readFileHandleChunks } from "../filesystem/readFileHandleChunks.js";
const LABEL = "ESP flash image";
/**
 * Inventory an ESP flash dump as its bootloader region, partition table and
 * partitions. The bootloader and app partitions are decoded as ESP images;
 * each entry is a positional read of the carrier, rechecked against its
 * identity.
 */
export class EspFlashImageArtifactReader {
    format = "esp-flash-image";
    #scope = new ArtifactResourceScope();
    #entries = new Map();
    #streams = new Set();
    #source;
    #located;
    #selection;
    #prepared;
    #metadata;
    #coverage;
    #closing = false;
    constructor(path, admitted, selection = {}) {
        const admission = admitted !== undefined && "kind" in admitted ? admitted : undefined;
        this.#source = new ArtifactFileSource(path, LABEL, admission?.source ??
            admitted);
        this.#located = admission?.location;
        this.#selection = selection;
    }
    formatMetadata() {
        return this.#metadata === undefined
            ? undefined
            : structuredClone(this.#metadata);
    }
    async prepareContainer(expectedSha256, signal) {
        await this.#scope.run(async () => {
            this.#assertOpen(signal);
            await this.#source.bindSha256(expectedSha256, signal);
        });
    }
    async *entries(signal, options) {
        await this.#scope.run(async () => {
            this.#assertOpen(signal);
            this.#prepared ??= this.#prepare(signal);
            await this.#prepared;
            await this.#source.read(signal);
        });
        this.#assertOpen(signal);
        if (this.#coverage !== undefined)
            options?.onCoverage?.({
                ...this.#coverage,
                limitations: [...this.#coverage.limitations],
            });
        for (const entry of this.#entries.values()) {
            this.#assertOpen(signal);
            yield copyArtifactEntry(entry);
        }
        this.#assertOpen(signal);
    }
    async open(entry, signal) {
        return this.#scope.run(async () => {
            this.#assertOpen(signal);
            const stored = this.#entries.get(entry.adapterKey);
            if (stored === undefined ||
                !sameArtifactEntry(entry, stored) ||
                stored.byteOffset === null ||
                stored.declaredSize === null)
                throw new ArtifactReaderFailure("integrity", `${LABEL} entry does not match its owning inventory`);
            const { handle } = await this.#source.read(signal);
            this.#assertOpen(signal);
            const source = stored.declaredSize === 0
                ? Readable.from([])
                : readFileHandleChunks(handle, {
                    start: stored.byteOffset,
                    end: stored.byteOffset + stored.declaredSize - 1,
                    signal,
                    cancellationFailure: (reason) => new ArtifactReaderFailure("cancelled", `${LABEL} read cancelled`, { cause: reason }),
                });
            const output = this.#entryStream(stored, signal);
            // Retirement can destroy the stream before its consumer listens.
            output.on("error", () => undefined);
            this.#streams.add(output);
            let producerComplete = false;
            const onAbort = () => {
                // Preserve active read/validation errors; after production, the caller
                // still owns buffered bytes and cancellation must retire that result.
                if (!producerComplete || output.destroyed)
                    return;
                output.destroy(new ArtifactReaderFailure("cancelled", `${LABEL} read cancelled`, {
                    cause: signal?.reason,
                }));
            };
            const retired = new Promise((resolve) => {
                output.once("close", () => {
                    this.#streams.delete(output);
                    signal?.removeEventListener("abort", onAbort);
                    resolve();
                });
            });
            signal?.addEventListener("abort", onAbort, { once: true });
            if (signal?.aborted)
                onAbort();
            void this.#scope
                .run(async () => {
                await Promise.all([
                    new Promise((resolve) => {
                        pipeline(source, output, () => {
                            producerComplete = true;
                            if (signal?.aborted)
                                onAbort();
                            resolve();
                        });
                    }),
                    retired,
                ]);
            })
                .catch((cause) => output.destroy(cause instanceof Error
                ? cause
                : new Error(`${LABEL} stream ownership failed`, { cause })));
            return output;
        });
    }
    async close() {
        this.#closing = true;
        for (const stream of this.#streams)
            stream.destroy(new ArtifactReaderFailure("unavailable", `${LABEL} reader closed`));
        await this.#scope.close();
        await this.#source.close();
        this.#entries.clear();
    }
    provenance() {
        return [];
    }
    #assertOpen(signal) {
        assertArtifactReadActive(signal);
        if (this.#closing)
            throw new ArtifactReaderFailure("unavailable", `${LABEL} reader is closed`);
    }
    async #prepare(signal) {
        const { handle, initial } = await this.#source.read(signal);
        const fileSize = initial.size;
        const location = this.#located ?? (await this.#locate(handle, fileSize, signal));
        const plan = planEspFlashLayout({
            fileSize,
            origin: location.origin,
            bootloader: location.bootloader,
            tableAddress: location.tableAddress,
            tableMethod: location.tableMethod,
            table: location.table,
        });
        const context = { handle, fileSize, signal };
        const facts = await this.#readFacts(context, plan);
        const images = await this.#decodeImages(context, plan);
        const written = await this.#readWritten(context, plan);
        // A changed carrier is an identity failure, not a different layout.
        await this.#source.read(signal);
        for (const region of plan.regions) {
            const entry = regionEntry(region, written.get(region), fileSize);
            this.#entries.set(entry.adapterKey, entry);
        }
        this.#metadata = layoutMetadata(location, plan, facts, images);
        const limitations = [
            ...location.limitations,
            ...(location.tableMethod === "scan"
                ? [
                    `The partition table at ${offsetText(location.tableAddress)} was found by scanning 0x1000-aligned flash sectors for a table whose MD5 verifies; the dump does not record the bootloader's configured table offset.`,
                ]
                : []),
            ...facts.limitations,
            ...erasedSlotLimitations(images, written),
        ];
        if (facts.coverage === "unknown" || limitations.length > 0)
            this.#coverage = { status: facts.coverage, limitations };
    }
    async #locate(handle, fileSize, signal) {
        const located = await locateEspFlashLayout(fileSize, (position, length) => readEspFlashRange({ handle, fileSize, signal }, position, length), this.#selection, { explicit: true, ...(signal === undefined ? {} : { signal }) });
        if (!located.ok)
            throw new ArtifactReaderFailure("unavailable", `${LABEL} layout is not recognized: ${located.error}`);
        return located.value;
    }
    async #readFacts(context, plan) {
        const otadataRecords = [];
        for (const { fileOffset, available } of plan.otadata?.records ?? [])
            otadataRecords.push(available
                ? await readEspFlashRange(context, fileOffset, ESP_OTA_SELECT_ENTRY_BYTES)
                : undefined);
        const gapFirstUnerased = [];
        for (const gap of plan.gaps) {
            this.#assertOpen(context.signal);
            gapFirstUnerased.push(await firstUnerasedInRange(context, { start: gap.offset, length: gap.length }, () => this.#assertOpen(context.signal)));
        }
        return finishEspFlashLayout(plan, { otadataRecords, gapFirstUnerased });
    }
    /**
     * Where each partition the dump holds is not erased flash, from one read
     * of the bytes the partitions cover, however many overlap.
     */
    async #readWritten(context, plan) {
        // A partition the dump holds none of has nothing to observe.
        const held = plan.regions.filter(({ partition, available }) => partition !== undefined && available > 0);
        this.#assertOpen(context.signal);
        const extents = await writtenExtents(context, held.map(({ fileOffset, available }) => ({
            start: fileOffset,
            length: available,
        })), () => this.#assertOpen(context.signal));
        return new Map(held.map((region, index) => [region, extents[index]]));
    }
    /**
     * ESP image facts for the bootloader region and each app partition.
     * Regions over the same bytes share one decode, however many the table
     * declares.
     */
    async #decodeImages(context, plan) {
        const images = new Map();
        const decoded = new Map();
        for (const region of plan.regions) {
            const image = region.role === "bootloader" ||
                (region.partition !== undefined && isEspAppPartition(region.partition));
            if (!image || region.available === 0)
                continue;
            this.#assertOpen(context.signal);
            const range = `${String(region.fileOffset)}+${String(region.available)}`;
            let facts = decoded.get(range);
            if (facts === undefined) {
                facts = await decodeEspFlashImage(context, { start: region.fileOffset, length: region.available }, () => this.#assertOpen(context.signal));
                decoded.set(range, facts);
            }
            // Each region owns its facts, so no metadata aliases another's.
            images.set(region, structuredClone(facts));
        }
        return images;
    }
    #entryStream(entry, signal) {
        let bytes = 0;
        const check = async () => {
            if (bytes !== entry.declaredSize)
                throw new ArtifactReaderFailure("integrity", `${LABEL} entry ended early: ${entry.path}`);
            await this.#source.read(signal);
        };
        return new Transform({
            transform(chunk, _encoding, callback) {
                bytes += chunk.length;
                callback(null, chunk);
            },
            flush(callback) {
                void check().then(() => callback(), (cause) => callback(cause instanceof Error
                    ? cause
                    : new Error(`${LABEL} read failed`, { cause })));
            },
        });
    }
}
/** App slots the bootloader finds empty that still hold written bytes. */
const erasedSlotLimitations = (images, written) => [...images].flatMap(([region, image]) => {
    const extent = written.get(region);
    const limitation = region.partition === undefined ||
        image.status !== "erased" ||
        extent === undefined
        ? undefined
        : espErasedSlotLimitation(region.path, extent);
    return limitation === undefined ? [] : [limitation];
});
/** One positional entry; a partition's declared flags stay metadata. */
const regionEntry = (region, written, fileSize) => ({
    path: region.path,
    ...(region.partition?.label === null || region.partition === undefined
        ? {}
        : { sourcePath: region.partition.label }),
    kind: "file",
    declaredSize: region.available,
    compressedSize: null,
    executable: false,
    // The table's encrypted flag says how a device stores the partition, not
    // that these bytes are ciphertext.
    encrypted: false,
    // A partition past the end holds no bytes; its entry sits at the end.
    byteOffset: Math.min(region.fileOffset, fileSize),
    declaredIntegrity: null,
    unpacked: false,
    limitations: region.available === 0
        ? [
            `${region.path} lies outside the dump: the file holds none of its ${String(region.length)} bytes.`,
        ]
        : region.available < region.length
            ? [
                `${region.path} is truncated: the dump holds ${String(region.available)} of its ${String(region.length)} bytes.`,
            ]
            : [],
    adapterKey: `esp-flash-image:${region.path}`,
    ...(region.partition === undefined
        ? {}
        : { formatMetadata: espFlashPartitionFacts(region.partition, written) }),
});
const layoutMetadata = (location, plan, facts, images) => {
    const bootloaderRegion = plan.regions.find(({ role }) => role === "bootloader");
    const bootloaderFacts = bootloaderRegion === undefined ? undefined : images.get(bootloaderRegion);
    const placed = new Set(plan.regions.flatMap(({ partition }) => partition === undefined ? [] : [partition.index]));
    const { bootloader, table } = location;
    return {
        kind: "esp-flash-image",
        flash_offset: location.origin,
        chip: bootloader === undefined
            ? null
            : {
                target: bootloader.chip.target,
                isa: bootloader.chip.isa,
                source: ESP_CHIP_TABLE_SOURCE,
            },
        bootloader: bootloaderRegion === undefined || bootloaderFacts === undefined
            ? null
            : {
                path: bootloaderRegion.path,
                flash_address: bootloaderRegion.flashAddress,
                region_size: bootloaderRegion.length,
                facts: bootloaderFacts,
            },
        partition_table: {
            flash_address: location.tableAddress,
            method: location.tableMethod,
            partition_count: table.partitions.length,
            md5: {
                status: table.md5.status,
                stored: table.md5.stored,
                computed: table.md5.computed,
            },
        },
        partitions_outside_dump: table.partitions
            .filter(({ index }) => !placed.has(index))
            .map((part) => espFlashPartitionFacts(part)),
        apps: [...images].flatMap(([region, image]) => region.partition === undefined
            ? []
            : [
                {
                    path: region.path,
                    partition_index: region.partition.index,
                    facts: image,
                },
            ]),
        otadata: facts.otadata === null
            ? null
            : {
                partition_index: facts.otadata.partition_index,
                records: facts.otadata.records.map((record) => ({ ...record })),
            },
        boot_selection: {
            ...facts.boot_selection,
            assumptions: [...facts.boot_selection.assumptions],
        },
        undescribed: [...facts.undescribed],
    };
};
