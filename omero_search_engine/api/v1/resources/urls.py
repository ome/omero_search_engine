#!/usr/bin/env python
# -*- coding: utf-8 -*-

# Copyright (C) 2022 University of Dundee & Open Microscopy Environment.
# All rights reserved.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

from . import resources
from flask import request, jsonify, make_response, g
from omero_search_engine.api.v1.resources.utils import is_datasource_public

import json
from omero_search_engine.api.v1.resources.utils import (
    search_resource_annotation,
    build_error_message,
    adjust_query_for_container,
    get_data_sources,
    # check_empty_string,
    search_resource_annotation_return_containers_only,
    get_working_data_source,
    is_authorized,
    search_using_main_attribute,
)
from omero_search_engine.api.v1.resources.resource_analyser import (
    search_value_for_resource,
    get_resource_attributes,
    get_resource_attribute_values,
    get_resource_names,
    get_key_values_return_contents,
    query_cached_bucket_part_value_keys,
    return_containers_images,
    search_keys_for_resource,
    search_keys_values_for_resource,
)
from omero_search_engine.api.v1.resources.utils import (
    get_resource_annotation_table,
    create_bff_file_response,
    write_bff,
)
from omero_search_engine.api.v1.resources.query_handler import (
    determine_search_results_,
    simple_search,
    query_validator,
)

# from ...auth.utils import get_jwt_from_request, isd datasource_public


@resources.route("/", methods=["GET"])
def index():
    return "OMERO search engine (API V1)"


@resources.route("/data_sources/", methods=["GET"])
def return_data_resources():
    """
    file: swagger_docs/datasources.yml
    """
    """
    used to return the available data resources
    """
    data_sources = get_data_sources()
    datasources = {}
    for ds in data_sources:
        if not is_datasource_public(ds):
            public = False
            if is_authorized(ds):
                public = False
            else:
                continue
        else:
            public = True
        datasources[ds] = {"Public": public}
    return jsonify(datasources)


@resources.route("/<resource_table>/searchannotation_page/", methods=["POST"])
def search_resource_page(resource_table):
    """
    used to get the next results page
    """
    if not (get_resource_annotation_table(resource_table)):
        resp_message = "No data for table {table}".format(table=resource_table)
        response = make_response(resp_message, 404)
        response.mimetype = "text/plain"
        return response

    data = request.data
    if not data:
        return jsonify(
            build_error_message(
                "Error: {error}".format(error="No query data is provided ")
            )
        )
    try:
        data = json.loads(data)
    except Exception:
        return jsonify(
            build_error_message(
                "{error}".format(error="No proper query data is provided ")
            )
        )

    if "query" in data:
        query = data["query"]
        validation_results = query_validator(query)
        if validation_results == "OK":
            bookmark = data.get("bookmark")
            raw_elasticsearch_query = None  # data.get("raw_elasticsearch_query")
            pagination_dict = data.get("pagination")
            return_containers = data.get("return_containers")
            data_source = get_working_data_source(request.args.get("data_source"))
            if return_containers:
                return_containers = json.loads(return_containers.lower())

            resource_list = search_resource_annotation(
                resource_table,
                query,
                raw_elasticsearch_query=raw_elasticsearch_query,
                bookmark=bookmark,
                pagination_dict=pagination_dict,
                return_containers=return_containers,
                data_source=data_source,
            )
            return jsonify(resource_list)
        else:
            return jsonify(build_error_message(validation_results))

    else:
        return jsonify(
            build_error_message(
                "Error: No query field is provided. please specify an id."
            )
        )


@resources.route("/<resource_table>/searchannotation/", methods=["POST"])
def search_resource(resource_table):
    """
    file: swagger_docs/searchannotation.yml
    """
    """
    API end point to search the annotation (key/value pair) for a resource 
    (resource table, e.g. image, project, study, ..)
    the request data contains a dict (query) which contains the query details.
    this version (1) uses Elastic search
    an example of a query dict is:
       q_data={"query":{'query_details':{"and_filters":and_filters,"or_filters":or_filters}}}  # noqa
       each of and_filtersand or_filters is a list of dict
       which contains the search conditions, 
       an example of and_filters is:
       and_filters=[{"Organism" : "Homo sapiens", "operator": "equals"},{"Gene Symbol": "NCAPD2", "operator": "equals"},{ "Cell Cycle Phase" :"anaphase", "operator": "equals"}] # noqa
       and_filters means that the results have to satisfy the conditions
       not_filters means that the results do not have to satisfy the conditions
       or_filters means that the results should satisfy at least one condition inside the filters
    """

    if not (get_resource_annotation_table(resource_table)):
        resp_message = "No data for table {table}".format(table=resource_table)
        response = make_response(resp_message, 404)
        response.mimetype = "text/plain"
        return response

    data = request.data
    if not data:
        return jsonify(
            build_error_message("{error}".format(error="No query data is provided "))
        )
    try:
        data = json.loads(data)
    except Exception:
        return jsonify(
            build_error_message(
                "{error}".format(error="No proper query data is provided.")
            )
        )

    if "query" in data:
        query = data["query"]
    elif "query_details" in data:
        query = data
    else:
        return jsonify(
            build_error_message(
                "Error: No query field is provided. please specify an id."
            )
        )

    # check if the app configuration will use ASYNCHRONOUS SEARCH or not.
    validation_results = query_validator(query)
    if validation_results == "OK":
        return_containers = request.args.get("return_containers")
        data_source = get_working_data_source(request.args.get("data_source"))
        if return_containers:
            return_containers = json.loads(return_containers.lower())

        resource_list = search_resource_annotation(
            resource_table,
            query,
            return_containers=return_containers,
            data_source=data_source,
        )
        return jsonify(resource_list)
    else:
        return jsonify(build_error_message(validation_results))


@resources.route("/<resource_table>/searchkeys/", methods=["GET"])
def search_keys(resource_table):
    """
    file: swagger_docs/search_for_keys.yml
    """
    key = request.args.get("key")
    data_source = get_working_data_source(request.args.get("data_source"))
    if not key:
        return jsonify(
            build_error_message("Error: {error}".format(error="No key is provided "))
        )
    return jsonify(search_keys_for_resource(resource_table, key, data_source))


@resources.route("/<resource_table>/searchvalues/", methods=["GET"])
def get_values_using_value(resource_table):
    """
    file: swagger_docs/search_for_any_value.yml
    """
    value = request.args.get("value")
    data_source = get_working_data_source(request.args.get("data_source"))
    if not value:
        return jsonify(
            build_error_message("Error: {error}".format(error="No value is provided "))
        )
    # check if resource_table is valid
    if not (get_resource_annotation_table(resource_table)):
        # If the resource does not exist, it will return a 404 with a message.
        resp_message = "No data for table {table}".format(table=resource_table)
        response = make_response(resp_message, 404)
        response.mimetype = "text/plain"
        return response

    # print (value, resource_table)
    key = request.args.get("key")
    if key:
        # If the key is provided it will restrict the search to the provided key.

        return query_cached_bucket_part_value_keys(
            key, value, data_source, resource_table
        )
    bookmark = request.args.get("bookmark")
    if bookmark:
        bookmark = bookmark.split(",")
        if bookmark and resource_table == "all":
            return jsonify(
                build_error_message(
                    "{error}".format(
                        error="Boomark is not supported 'all', "
                        "it should be used with individual resources"
                    )
                )
            )

        if len(bookmark) != 3:
            return jsonify(
                build_error_message(
                    "{error}".format(
                        error="Bookmark should be a comma-delimited string, "
                        "e.g. 4,9,44a90c1a-3271-448a-ba60-c391f885bc34"
                    )
                )
            )
        if not bookmark[0].isdigit() or not bookmark[1].isdigit():
            return jsonify(
                build_error_message(
                    "{error}".format(
                        error="The first two items in the bookmark should be intgers"
                    )
                )
            )
    return jsonify(
        search_value_for_resource(resource_table, value, data_source, bookmark)
    )


@resources.route("/query", methods=["GET"])
def query():
    """
    file: swagger_docs/query.yml
    """
    search_term = request.args.get("search_term")
    if not search_term:
        return jsonify(build_error_message("No search_term is provided "))
    resource = request.args.get("resource")
    data_source = request.args.get("data_source")
    operator = request.args.get("operator")
    if not operator:
        operator = "contains"
    search_by = request.args.get("search_by")
    if not search_by:
        search_by = "all"
    if not resource:
        resource = "all"
    results = {}
    if search_term.isdigit() and search_by in ["id", "all"]:
        results["id"] = search_using_main_attribute(
            "id", search_term, resource, operator, data_source
        )
    if search_by in ["name", "all"]:
        results["name"] = search_using_main_attribute(
            "name", search_term, resource, operator, data_source
        )
    if search_by in ["key_value", "all"]:
        results["kay_value"] = search_keys_values_for_resource(
            resource, search_term, data_source, operator
        )
    return jsonify(results)


@resources.route("/<resource_table>/searchvaluesusingkey/", methods=["GET"])
def search_values_for_a_key(resource_table):
    """
    file: swagger_docs/searchvaluesusingkey.yml
    """
    key = request.args.get("key")
    if not key:
        return jsonify(build_error_message("No key is provided "))

    # csv is a flag true of false,
    # default is false
    # if it sets to true, a CSV file content will be sent instead of dict
    csv = request.args.get("csv")
    data_source = get_working_data_source(request.args.get("data_source"))
    if csv:
        try:
            csv = json.loads(csv.lower())
        except Exception:
            csv = False

    return get_key_values_return_contents(key, resource_table, data_source, csv)


# getannotationkeys==> keys
@resources.route("/<resource_table>/keys/", methods=["GET"])
def get_resource_keys(resource_table):
    """
    file: swagger_docs/getannotationkeys.yml
    """

    """
     return the keys for a resource or all the resources
    """
    mode = request.args.get("mode")
    data_source = get_working_data_source(request.args.get("data_source"))
    resource_keys = get_resource_attributes(
        resource_table, data_source=data_source, mode=mode
    )
    return jsonify(resource_keys)


@resources.route("/<resource_table>/getannotationvalueskey/", methods=["GET"])
def get_resource_key_value(resource_table):
    """
    file= swagger_docs/getannotationvalueskey.yml
    """

    """
    get the values for a key for a specific resource
    """
    key = request.args.get("key")
    if not key:
        return jsonify(build_error_message("No key is provided"))
    if key != "name":
        return jsonify(get_resource_attribute_values(resource_table, key))
    else:
        return jsonify(get_resource_names("all"))


# getresourcenames==>names
@resources.route("/<resource_table>/names/", methods=["GET"])
def get_resource_names_(resource_table):
    """
    file: swagger_docs/getresourcenames.yml
    """
    """
    Query the available attributes for a specific resource
    """
    if not (get_resource_annotation_table(resource_table)):
        resp_message = "No data for table {table}".format(table=resource_table)
        response = make_response(resp_message, 404)
        response.mimetype = "text/plain"
        return response

    value = request.args.get("value")
    description = request.args.get("use_description")
    data_source = get_working_data_source(request.args.get("data_source"))
    if description:
        if description.lower() in ["true", "false"]:
            description = json.loads(description.lower())
        elif description == "1":
            description = True
        else:
            description = False
    return jsonify(
        get_resource_names(
            resource_table, value, description, data_source, return_orginal_format=True
        )
    )


@resources.route("/submitquery/containers/", methods=["POST"])
def submit_query_return_containers():
    """
    file: swagger_docs/submitquery_returncontainers.yml
    """
    query = request.data
    if not query or len(query.decode().strip()) == 0:
        query = {}
    else:
        try:
            query = json.loads(query)
        except Exception:
            query_error = "query parsing error: %s" % query
            return jsonify(build_error_message(query_error))

        # return jsonify(build_error_message("No query is provided"))
    if len(query) > 0:
        adjust_query_for_container(query)
    return_columns = request.args.get("return_columns")
    data_source = get_working_data_source(request.args.get("data_source"))

    if return_columns:
        try:
            return_columns = json.loads(return_columns.lower())
        except Exception:
            return_columns = False
    if len(query) > 0:
        validation_results = query_validator(query)
        if validation_results == "OK":
            return jsonify(
                search_resource_annotation_return_containers_only(
                    query,
                    data_source,
                    return_columns,
                    True,
                )
            )
            """
            return jsonify(
                determine_search_results_(
                    query,
                    data_source=data_source,
                    return_columns=return_columns,
                    return_containers=True,
                )
            )
        """

        else:
            return jsonify(build_error_message(validation_results))
    else:
        return jsonify(return_containers_images(data_source))


@resources.route("/submitquery/", methods=["POST"])
def submit_query():
    """
    file: swagger_docs/submitquery.yml
    """
    try:
        query = json.loads(request.data)
    except Exception:
        query = None
    if not query:
        return jsonify(build_error_message("No query is provided"))
    adjust_query_for_container(query)
    return_columns = request.args.get("return_columns")
    return_bff = request.args.get("return_bff")
    asynchronize_run = request.args.get("asynchronize_run")
    data_source = get_working_data_source(request.args.get("data_source"))
    from omero_search_engine import search_omero_app

    # get the original page size
    page_size = search_omero_app.config.get("PAGE_SIZE")
    if return_bff:
        return_bff = json.loads(return_bff)
        # Temporary increase the results limits to MAX_PAGE_SIZE
        if return_bff:
            search_omero_app.config["PAGE_SIZE"] = search_omero_app.config.get(
                "MAX_PAGE_SIZE"
            )

    if return_columns:
        try:
            return_columns = json.loads(return_columns.lower())
        except Exception:
            return_columns = False
    validation_results = query_validator(query)
    if validation_results == "OK":
        if not asynchronize_run:
            results = determine_search_results_(
                query, data_source=data_source, return_columns=return_columns
            )
            if return_bff:
                # Restore the original page size
                search_omero_app.config["PAGE_SIZE"] = page_size
                resource = "image"
                file_contents = write_bff(
                    results.get("results").get("results"), return_contents=return_bff
                )
                return create_bff_file_response(
                    file_contents,
                    results.get("results").get("bookmark"),
                    results.get("results").get("pagination"),
                    resource,
                )
            else:
                return jsonify(results)
        else:
            from omero_search_engine.api.v1.resources.asyn_queries.asynchronized_queries import (  # noqa
                add_query,
            )

            job = add_query.apply_async((query, data_source, True), queue="queries")
            return jsonify({"query_id": job.id})

    else:
        return jsonify(build_error_message(validation_results))


@resources.route("/async_submitquery/", methods=["POST"])
def async_submitquery():
    """
    file: swagger_docs/async_submitquery.yml
    """
    try:
        query = json.loads(request.data)
    except Exception:
        query = None
    if not query:
        return jsonify(build_error_message("No query is provided"))
    adjust_query_for_container(query)
    data_source = get_working_data_source(request.args.get("data_source"))
    validation_results = query_validator(query)
    if validation_results == "OK":
        from omero_search_engine.api.v1.resources.asyn_queries.asynchronized_queries import (  # noqa
            add_query,
            check_tasks_status,
        )

        exist_query_id = check_tasks_status(query, data_source)
        if exist_query_id:
            return jsonify(
                {
                    "message ": "Existing query, please use the attached query id "
                    "to retrieve the results",
                    "query_id": exist_query_id,
                }
            )
        job = add_query.apply_async((query, data_source, True), queue="queries")
        # res=add_query.apply_async(("query", "args"), queue="queries")
        return jsonify({"query_id": job.id})

    else:
        return jsonify(build_error_message(validation_results))


@resources.route("/<resource_table>/search/", methods=["GET"])
def search(resource_table):
    """
    file: swagger_docs/search.yml
    """
    from omero_search_engine import search_omero_app

    data_source = get_working_data_source(request.args.get("data_source"))
    search_omero_app.config.get("PAGE_SIZE")
    key = request.args.get("key")
    asynchronize_run = request.args.get("asynchronize_run")
    value = request.args.get("value")
    study = request.args.get("study")
    return_bff = request.args.get("return_bff")
    case_sensitive = request.args.get("case_sensitive")
    operator = request.args.get("operator")
    bookmark = request.args.get("bookmark")
    random_results = request.args.get("random_results")

    # get the original page size
    page_size = search_omero_app.config.get("PAGE_SIZE")
    if return_bff:
        return_bff = json.loads(return_bff)
        # Temporary increase the results limits to MAX_PAGE_SIZE
        if return_bff:
            search_omero_app.config["PAGE_SIZE"] = search_omero_app.config.get(
                "MAX_PAGE_SIZE"
            )
    # data_source = get_working_data_source(request.args.get("data_source"))
    if random_results:
        if not random_results.isdigit():
            return build_error_message(
                "random_results parameter should have an integer value"
            )
        else:
            random_results = int(random_results)
    else:
        random_results = 0
    return_containers = request.args.get("return_containers")
    if return_containers:
        return_containers = json.loads(return_containers.lower())
    if not asynchronize_run:
        results = simple_search(
            key,
            value,
            operator,
            case_sensitive,
            bookmark,
            resource_table,
            study,
            data_source,
            return_containers,
            random_results=random_results,
        )
        if return_bff:
            # restore the original page size
            search_omero_app.config["PAGE_SIZE"] = page_size
            resource = "image"
            from utils import write_bff

            file_contents = write_bff(
                results.get("results").get("results"), return_contents=return_bff
            )
            bookmark = results.get("results").get("bookmark")
            pagination = results.get("results").get("pagination")
            return create_bff_file_response(
                file_contents, bookmark, pagination, resource
            )
        return jsonify(results)
    else:
        from omero_search_engine.api.v1.resources.asyn_queries.asynchronized_queries import (  # noqa
            add_query,
        )

        if not operator:
            operator = "equals"
        if key:
            and_filters = [
                {
                    "name": key,
                    "value": value,
                    "operator": operator,
                    "resource": resource_table,
                }
            ]
        else:
            and_filters = [
                {"value": value, "operator": operator, "resource": resource_table}
            ]

        query = {"and_filters": and_filters}

        query["case_sensitive"] = case_sensitive

        job = add_query.apply_async((query, data_source), queue="queries")
        # res=add_query.apply_async(("query", "args"), queue="queries")

        return jsonify({"query_id": job.id})


@resources.route("/<resource_table>/container_keyvalues/", methods=["GET"])
def container_key_values_search(resource_table):
    """
    file: swagger_docs/container_keyvalues.yml
    """
    from omero_search_engine.api.v1.resources.resource_analyser import (
        get_container_values_for_key,
    )

    key = request.args.get("key")
    container_name = request.args.get("container_name")
    data_source = get_working_data_source(request.args.get("data_source"))
    if not container_name or not key:
        return build_error_message("Container name and key are required")
    csv = request.args.get("csv")
    if csv:
        try:
            csv = json.loads(csv.lower())
        except Exception:
            csv = None
    results = get_container_values_for_key(
        resource_table, container_name, csv, ret_data_source=data_source, key=key
    )
    return results


@resources.route("/container_images/", methods=["GET"])
def container_images():
    """
    file: swagger_docs/container_images.yml
    """
    data_source = get_working_data_source(request.args.get("data_source"))
    if not is_datasource_public(data_source):
        token = getattr(g, "token", None).get(data_source)
        if not token or not token["is_valid"] or not token["is_admin"]:
            return build_error_message(
                "Data source is private, "
                "Admin only can access this url, please provide an authorization token"
            )
    return return_containers_images(data_source)


@resources.route("/<resource_table>/container_keys/", methods=["GET"])
def container_keys_search(resource_table):
    """
    file: swagger_docs/container_keys.yml
    """
    from omero_search_engine.api.v1.resources.resource_analyser import (
        get_container_values_for_key,
    )

    container_name = request.args.get("container_name")
    if not container_name:
        return build_error_message("Container name is required")

    csv = request.args.get("csv")
    data_source = get_working_data_source(request.args.get("data_source"))
    if csv:
        try:
            csv = json.loads(csv.lower())
        except Exception:
            csv = False
    results = get_container_values_for_key(
        resource_table, container_name, csv, ret_data_source=data_source
    )
    return results


# to do: add query to return the results withiz the sub-container
@resources.route("/sub_container_images/", methods=["POST"])
def sub_container_images():
    """
    file: swagger_docs/sub_container_images.yml
    """
    from omero_search_engine import search_omero_app
    from omero_search_engine.api.v1.resources.resource_analyser import (
        get_containers_no_images,
    )

    container_name = request.args.get("container_name")
    if not container_name:
        return jsonify(
            build_error_message("{error}".format(error="Container name is required."))
        )
    data = request.data
    data_source = get_working_data_source(request.args.get("data_source"))
    query = {}
    if data:
        try:
            data = json.loads(data)
        except Exception as e:
            search_omero_app.logger.info("Error : %s" % str(e))
            return jsonify(
                build_error_message(
                    "{error}".format(error="No proper query data provided.")
                )
            )
        if "query_details" in data:
            query = data["query_details"]
    return jsonify(
        get_containers_no_images(
            container_name=container_name, query_details=query, data_source=data_source
        )
    )


@resources.route("/<resource_table>/container_filterkeyvalues/", methods=["POST"])
def container_key_values_filter(resource_table):
    """
    file: swagger_docs/container_filterkeyvalues.yml
    """
    from omero_search_engine.api.v1.resources.resource_analyser import (
        get_container_values_for_key,
    )

    key = request.args.get("key")
    container_name = request.args.get("container_name")
    data_source = get_working_data_source(request.args.get("data_source"))
    if not container_name or not key:
        return build_error_message("Container name and key are required")
    data = request.data
    if data and len(data) > 0:
        try:
            query = json.loads(data)
        except Exception:
            return jsonify(
                build_error_message(
                    "{error}".format(error="No proper query data provided ")
                )
            )
    else:
        query = {}
    if len(query) > 0:
        adjust_query_for_container(query)
        validation_results = query_validator(query)
        if validation_results != "OK":
            return jsonify(build_error_message(validation_results))
    return get_container_values_for_key(
        resource_table,
        container_name,
        csv=None,
        ret_data_source=data_source,
        key=key,
        query=query,
    )


@resources.route("/container_data/", methods=["GET"])
def get_container_data():
    """
    file: swagger_docs/container_data.yml
    """

    supported_file_types = ["csv", "parquet", "json"]
    container_type = request.args.get("container_type")
    container_name = request.args.get("container_name")  #
    data_source = request.args.get("data_source")

    if not is_datasource_public(data_source):
        token = getattr(g, "token", None).get("data_source")
        if not token or not token["is_valid"] or not token["is_admin"]:
            return build_error_message(
                "Data source is private, "
                "Admin only can access this url, please provide an authorization token"
            )
    file_type = request.args.get("file_type")
    if not file_type:
        file_type = "parquet"
    else:
        file_type = file_type.strip().lower()
        if file_type.lower() not in supported_file_types:
            return "File type '%s' is not supported" % file_type

    if not container_name or not container_type:
        return "Both container type and name are required attributes."
    from utils import get_file_data

    return get_file_data(container_type, container_name, file_type.lower(), data_source)


def check_query_status(query_id):
    from omero_search_engine.api.v1.resources.asyn_queries.asynchronized_queries import (  # noqa
        check_single_task,
    )

    results = check_single_task(query_id)
    return results


@resources.route("/check_query_job/", methods=["GET"])
def check_query_job():
    """
    file: swagger_docs/check_query_job.yml
    """
    query_id = request.args.get("query_id")
    results = check_query_status(query_id)
    return results


@resources.route("/return_query_results/", methods=["GET"])
def return_query_results():
    """
    file: swagger_docs/return_query_results.yml
    """
    query_id = request.args.get("query_id")
    file_type = request.args.get("file_type")
    if not file_type:
        file_type = "parquet"
    results = check_query_status(query_id)
    # file_name=os.path.join(app_config.JOBS_FOLDER, f"{job_id}.csv")
    if results.get("status") == "SUCCESS":
        if results.get("Result") and not isinstance(results.get("Result"), str):
            file_name = results.get("Result").get(file_type.lower())
            if file_name:
                from omero_search_engine import search_omero_app
                from flask import Response

                queries_folder = search_omero_app.config.get("QUERIES_FOLDER")
                response = Response()
                response.headers["Content-Type"] = "application/octet-stream"
                response.headers["Content-Disposition"] = (
                    f'attachment; filename="{file_name}"'
                )
                response.headers["X-Accel-Redirect"] = (
                    f"/send_file/{queries_folder}{file_name}"
                )
                return response

            else:
                return (
                    jsonify(
                        {
                            "error": f"The results file for this Query (query id "
                            f"='{query_id}') is missing"
                        }
                    ),
                    500,
                )
        else:
            return (
                jsonify(
                    {
                        "error": f"Query (query id ={query_id}') is "
                        f"{results.get("status")}, it did not return any results"
                    }
                ),
                500,
            )
    return (
        jsonify(
            {
                "error": f"Query status for (query id ='{query_id})' "
                f"is {results.get('status')}"
            }
        ),
        500,
    )


@resources.route("/search_using_resource_id/", methods=["GET"])
def search_using_resource_id():
    """
    file: swagger_docs/search_using_resource_id.yml
    """
    id = request.args.get("id")
    resource = request.args.get("resource")
    data_source = request.args.get("data_source")
    if not resource:
        resource = "all"
    results = search_using_main_attribute("id", id, resource, "equals, ", data_source)
    return results
