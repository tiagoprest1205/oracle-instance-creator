import oci
import sys
import os

AVAILABILITY_DOMAIN = "ajbg:SA-SAOPAULO-1-AD-1"
SHAPE = "VM.Standard.A1.Flex"
INSTANCE_NAME = "instance-ratoeira"
OCPUS = 2
MEMORY_GB = 12
BOOT_VOLUME_GB = 200


def main():
    config = {
        "user": os.environ["OCI_USER_OCID"],
        "fingerprint": os.environ["OCI_FINGERPRINT"],
        "tenancy": os.environ["OCI_TENANCY_OCID"],
        "region": os.environ["OCI_REGION"],
        "key_content": os.environ["OCI_PRIVATE_KEY"],
    }

    compute = oci.core.ComputeClient(config)
    compartment_id = os.environ["OCI_TENANCY_OCID"]
    subnet_id = os.environ["OCI_SUBNET_OCID"]
    ssh_public_key = os.environ["OCI_SSH_PUBLIC_KEY"]

    # Check if instance already exists
    instances = compute.list_instances(compartment_id=compartment_id).data
    running = [i for i in instances if i.display_name == INSTANCE_NAME
               and i.lifecycle_state not in ("TERMINATED", "TERMINATING")]
    if running:
        print(f"Instance already exists: {running[0].id} ({running[0].lifecycle_state})")
        sys.exit(0)

    # Find latest Ubuntu 24.04 ARM image
    images = compute.list_images(
        compartment_id=compartment_id,
        operating_system="Canonical Ubuntu",
        operating_system_version="24.04",
        shape=SHAPE,
        sort_by="TIMECREATED",
        sort_order="DESC",
    ).data
    if not images:
        print("ERROR: No Ubuntu 24.04 image found for ARM shape")
        sys.exit(1)
    image_id = images[0].id
    print(f"Using image: {images[0].display_name}")

    # Try to create the instance
    try:
        result = compute.launch_instance(
            launch_instance_details=oci.core.models.LaunchInstanceDetails(
                availability_domain=AVAILABILITY_DOMAIN,
                compartment_id=compartment_id,
                display_name=INSTANCE_NAME,
                shape=SHAPE,
                shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
                    ocpus=OCPUS,
                    memory_in_gbs=MEMORY_GB,
                ),
                source_details=oci.core.models.InstanceSourceViaImageDetails(
                    source_type="image",
                    image_id=image_id,
                    boot_volume_size_in_gbs=BOOT_VOLUME_GB,
                ),
                create_vnic_details=oci.core.models.CreateVnicDetails(
                    subnet_id=subnet_id,
                    assign_public_ip=True,
                ),
                metadata={"ssh_authorized_keys": ssh_public_key},
            )
        )
        instance = result.data
        print(f"SUCCESS! Instance created: {instance.id}")
        # Exit 1 so GitHub sends a failure notification email — the instance IS ready
        sys.exit(1)
    except oci.exceptions.ServiceError as e:
        if "capacity" in str(e.message).lower():
            print(f"Out of capacity — will retry next run.")
            sys.exit(0)
        print(f"Unexpected OCI error {e.status}: {e.message}")
        sys.exit(1)


if __name__ == "__main__":
    main()
